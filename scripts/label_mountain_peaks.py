"""
Label mountain peaks - QGIS Processing script

Draws each summit as a small triangle with its name arched above it and its height
curved below it. Works on any point layer, in any CRS, and stays editable: the result
is a normal layer with normal rule-based labels.

Install: Processing Toolbox > Python icon > Add Script to Toolbox...
"""
import re

from qgis.PyQt.QtCore import QCoreApplication, QVariant
from qgis.PyQt.QtGui import QColor, QFont, QFontDatabase
from qgis.core import (
    Qgis, QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsDistanceArea,
    QgsFeature, QgsFeatureSink, QgsField, QgsFields, QgsLabeling, QgsLabelLineSettings, QgsMarkerSymbol,
    QgsPalLayerSettings, QgsProcessing, QgsProcessingAlgorithm, QgsProcessingException,
    QgsProcessingLayerPostProcessorInterface, QgsProcessingParameterBoolean,
    QgsProcessingParameterColor, QgsProcessingParameterDefinition,
    QgsProcessingParameterEnum, QgsProcessingParameterFeatureSink,
    QgsProcessingParameterFeatureSource, QgsProcessingParameterField,
    QgsProcessingParameterNumber, QgsProcessingParameterString, QgsProperty,
    QgsPropertyCollection, QgsRuleBasedLabeling, QgsSingleSymbolRenderer,
    QgsTextFormat, QgsWkbTypes)

try:                                   # QGIS 3.38 and later, including QGIS 4
    from qgis.PyQt.QtCore import QMetaType
    TEXT, REAL = QMetaType.Type.QString, QMetaType.Type.Double
    QgsField("t", TEXT)
except (AttributeError, TypeError):    # older QGIS 3
    TEXT, REAL = QVariant.String, QVariant.Double

FONTS = ["TeX Gyre Adventor", "Century Gothic", "URW Gothic", "Questrial", "Montserrat", "Arial"]


def number_type(kind):
    """Double / Integer for QgsProcessingParameterNumber, old and new API."""
    try:
        return getattr(Qgis.ProcessingNumberParameterType, kind)
    except AttributeError:
        return getattr(QgsProcessingParameterNumber, kind)


# One millimetre on paper, in units of the map (metres, degrees or feet).
MM = """with_variable('mm', @map_scale / 1000 * CASE
  WHEN @map_units ILIKE 'degree%' THEN 1 / 111320.0
  WHEN @map_units ILIKE '%feet%' THEN 1 / 0.3048
  ELSE 1 END,
with_variable('p', transform($geometry, @layer_crs, @map_crs),
"""
END = "))"


def name_arc(lift, flat, track):
    """Arc above the summit. It gets wider and flatter as the name gets longer."""
    return MM + f"""with_variable('r', max({flat * 5:.3f}, {flat * track:.3f} * length("peak_name")) * @mm,
  transform(make_line(array_foreach(generate_series(-80, 80, 4),
    project(project(@p, @r - {lift:.3f} * @mm, pi()), @r, radians(@element)))),
    @map_crs, @layer_crs))""" + END


def height_arc_below(gap):
    return MM + f"""transform(make_line(array_foreach(generate_series(255, 105, -5),
    project(project(@p, {gap - 3.8:.3f} * @mm, pi()), 3.8 * @mm, radians(@element)))),
    @map_crs, @layer_crs)""" + END


class LabelStyler(QgsProcessingLayerPostProcessorInterface):
    """Applies the symbol and labels once the result has been loaded into the project."""

    def __init__(self, opts):
        super().__init__()
        self.o = opts

    def text_format(self, size, spacing):
        o = self.o
        font = QFont(o["font"])
        font.setBold(True)
        font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, spacing)
        fmt = QgsTextFormat()
        fmt.setFont(font)
        fmt.setSize(size)
        fmt.setColor(o["color"])
        buf = fmt.buffer()
        buf.setEnabled(o["halo_size"] > 0)
        buf.setSize(o["halo_size"])
        buf.setColor(o["halo"])
        fmt.setBuffer(buf)
        return fmt

    def rule(self, title, field, size, spacing, arc):
        s = QgsPalLayerSettings()
        s.fieldName = field
        s.isExpression = False
        s.setFormat(self.text_format(size, spacing))
        s.geometryGeneratorEnabled = True
        s.geometryGenerator = arc
        try:
            s.geometryGeneratorType = Qgis.GeometryType.Line
        except (AttributeError, TypeError):
            s.geometryGeneratorType = QgsWkbTypes.LineGeometry
        try:
            s.placement = Qgis.LabelPlacement.Curved
        except (AttributeError, TypeError):
            s.placement = QgsPalLayerSettings.Curved
        line = s.lineSettings()
        try:
            line.setPlacementFlags(Qgis.LabelLinePlacementFlags(Qgis.LabelLinePlacementFlag.OnLine))
        except (AttributeError, TypeError):
            line.setPlacementFlags(QgsLabeling.LinePlacementFlags(QgsLabeling.LinePlacementFlag.OnLine))
        line.setOverrunDistance(4)
        # hold the middle of the text on the middle of the arc; otherwise it slides sideways
        line.setLineAnchorPercent(0.5)
        try:
            line.setAnchorType(QgsLabelLineSettings.AnchorType.Strict)
            line.setAnchorTextPoint(QgsLabelLineSettings.AnchorTextPoint.CenterOfText)
        except AttributeError:
            pass
        s.setLineSettings(line)
        s.maxCurvedCharAngleIn = 60
        s.maxCurvedCharAngleOut = -60
        try:
            place = s.placementSettings()
            place.setOverlapHandling(Qgis.LabelOverlapHandling.AllowOverlapIfRequired
                                     if self.o["overlap"] else Qgis.LabelOverlapHandling.PreventOverlap)
            s.setPlacementSettings(place)
        except AttributeError:
            s.displayAll = self.o["overlap"]
        if self.o["has_height"]:           # higher peaks win when space is short
            props = s.dataDefinedProperties()
            try:
                key = QgsPalLayerSettings.Property.Priority
            except AttributeError:
                key = QgsPalLayerSettings.Priority
            props.setProperty(key, QgsProperty.fromExpression('min(10, coalesce("peak_h", 0) / 500)'))
            s.setDataDefinedProperties(props)
        r = QgsRuleBasedLabeling.Rule(s)
        r.setDescription(title)
        return r

    def postProcessLayer(self, layer, context, feedback):
        o = self.o
        layer.setRenderer(QgsSingleSymbolRenderer(QgsMarkerSymbol.createSimple({
            "name": "triangle", "size": str(o["symbol"]), "color": o["color"].name(),
            "outline_color": o["halo"].name(), "outline_width": "0.25"})))
        ns, hs = o["name_size"], o["height_size"]
        pt = 0.3528                                      # one point in millimetres
        track = (0.86 * ns * pt + o["spacing"] * pt) / 2.0
        half = o["symbol"] / 2
        root = QgsRuleBasedLabeling.Rule(None)
        under = o["has_height"] and o["under_name"]
        lift = half + 0.55 + (hs * pt * 0.95 + 0.35 if under else 0) + ns * pt * 0.12
        root.appendChild(self.rule("Name", "peak_name", ns, o["spacing"], name_arc(lift, o["flat"], track)))
        if o["has_height"]:
            arc = name_arc(half + 0.45, o["flat"], track * 0.8) if under else height_arc_below(half + 0.6 + hs * pt * 0.8)
            root.appendChild(self.rule("Height", "peak_txt", hs, 0, arc))
        layer.setLabeling(QgsRuleBasedLabeling(root))
        layer.setLabelsEnabled(True)
        layer.triggerRepaint()


class LabelMountainPeaks(QgsProcessingAlgorithm):
    INPUT, NAME, HEIGHT, UNIT, MIN_H, APART = "INPUT", "NAME", "HEIGHT", "UNIT", "MIN_H", "APART"
    UPPER, POS, OVERLAP, OUTPUT = "UPPER", "POS", "OVERLAP", "OUTPUT"
    FONT, NAME_SIZE, HEIGHT_SIZE, SPACING = "FONT", "NAME_SIZE", "HEIGHT_SIZE", "SPACING"
    FLAT, SYMBOL, COLOR, HALO, HALO_SIZE = "FLAT", "SYMBOL", "COLOR", "HALO", "HALO_SIZE"

    def tr(self, text):
        return QCoreApplication.translate("LabelMountainPeaks", text)

    def createInstance(self):
        return LabelMountainPeaks()

    def name(self):
        return "labelmountainpeaks"

    def displayName(self):
        return self.tr("Label mountain peaks (arched)")

    def group(self):
        return self.tr("Cartography")

    def groupId(self):
        return "cartography"

    def shortHelpString(self):
        return self.tr(
            "Labels summits in the style of classic relief maps: a small triangle, the name arched "
            "above it and the height curved below it.\n\n"
            "<b>Keep only the highest peak within (km)</b> thins a crowded map. Use 0 to label every "
            "peak. For all of Tanzania on one A4 page, try 60; for one region, about 20.\n\n"
            "<b>Arc flatness</b>: 1 is the normal curve, higher is flatter.\n\n"
            "Labels are sized in millimetres and points on paper, so they keep their size when you "
            "zoom or export a layout. If a name disappears, raise the flatness a little.\n\n"
            "The result is an ordinary layer. Change its font, colour or size under "
            "Layer Properties > Labels.")

    def initAlgorithm(self, config=None):
        real, whole = number_type("Double"), number_type("Integer")
        add = self.addParameter
        add(QgsProcessingParameterFeatureSource(self.INPUT, self.tr("Peaks (points)"),
                                                [QgsProcessing.SourceType.TypeVectorPoint]
                                                if hasattr(QgsProcessing, "SourceType")
                                                else [QgsProcessing.TypeVectorPoint]))
        add(QgsProcessingParameterField(self.NAME, self.tr("Name field"), "label", self.INPUT))
        add(QgsProcessingParameterField(self.HEIGHT, self.tr("Height field"), "height", self.INPUT, optional=True))
        add(QgsProcessingParameterString(self.UNIT, self.tr("Height unit"), "m", optional=True))
        add(QgsProcessingParameterNumber(self.MIN_H, self.tr("Skip peaks lower than"), real, 0, optional=True))
        add(QgsProcessingParameterNumber(self.APART, self.tr("Keep only the highest peak within (km), 0 = keep all"),
                                         real, 20, minValue=0))
        add(QgsProcessingParameterEnum(self.POS, self.tr("Height position"),
                                       [self.tr("Below the summit"), self.tr("Under the name, above the summit")],
                                       defaultValue=0))
        add(QgsProcessingParameterBoolean(self.UPPER, self.tr("Names in CAPITALS"), True))
        add(QgsProcessingParameterBoolean(self.OVERLAP, self.tr("Show labels even where they overlap"), True))
        extra = [
            QgsProcessingParameterString(self.FONT, self.tr("Font (blank = best match installed)"), "", optional=True),
            QgsProcessingParameterNumber(self.NAME_SIZE, self.tr("Name size (points)"), real, 7, minValue=2),
            QgsProcessingParameterNumber(self.HEIGHT_SIZE, self.tr("Height size (points)"), real, 6, minValue=2),
            QgsProcessingParameterNumber(self.SPACING, self.tr("Letter spacing in names (points)"), real, 1, minValue=0),
            QgsProcessingParameterNumber(self.FLAT, self.tr("Arc flatness"), real, 1, minValue=0.7, maxValue=5),
            QgsProcessingParameterNumber(self.SYMBOL, self.tr("Triangle size (mm)"), real, 2, minValue=0.5),
            QgsProcessingParameterColor(self.COLOR, self.tr("Text and triangle colour"), QColor("#2b2720")),
            QgsProcessingParameterColor(self.HALO, self.tr("Halo colour"), QColor("#fcf7e4")),
            QgsProcessingParameterNumber(self.HALO_SIZE, self.tr("Halo width (mm)"), real, 0.5, minValue=0),
        ]
        for p in extra:
            try:
                flag = Qgis.ProcessingParameterFlag.Advanced
                p.setFlags(p.flags() | flag)
            except (AttributeError, TypeError):
                p.setFlags(p.flags() | QgsProcessingParameterDefinition.FlagAdvanced)
            add(p)
        add(QgsProcessingParameterFeatureSink(self.OUTPUT, self.tr("Labelled peaks")))

    @staticmethod
    def to_number(value):
        """Reads 2614, '2,614 m' or '2614.5'; returns None when there is no number."""
        if value is None or (hasattr(value, "isNull") and value.isNull()):
            return None
        if isinstance(value, (int, float)):
            return float(value)
        hit = re.search(r"-?\d+(\.\d+)?", str(value).replace(",", "").replace("\u202f", ""))
        return float(hit.group()) if hit else None

    def processAlgorithm(self, parameters, context, feedback):
        src = self.parameterAsSource(parameters, self.INPUT, context)
        if src is None:
            raise QgsProcessingException(self.invalidSourceError(parameters, self.INPUT))
        num = lambda k: self.parameterAsDouble(parameters, k, context)
        yes = lambda k: self.parameterAsBoolean(parameters, k, context)
        text = lambda k: self.parameterAsString(parameters, k, context)
        name_field, height_field, unit = text(self.NAME), text(self.HEIGHT), text(self.UNIT).strip()
        low, apart = num(self.MIN_H), num(self.APART)

        peaks, blank = [], 0
        for f in src.getFeatures():
            title = f[name_field]
            title = "" if title is None or str(title) == "NULL" else str(title).strip()
            if not title or not f.hasGeometry() or f.geometry().isEmpty():
                blank += 1
                continue
            h = self.to_number(f[height_field]) if height_field else None
            if height_field and low and (h is None or h < low):
                continue
            peaks.append((h, title, f))
        if blank:
            feedback.pushInfo(self.tr("Skipped {} points with no name or location.").format(blank))

        if apart > 0:
            if not height_field:
                feedback.pushWarning(self.tr("Thinning needs a height field, so every peak was kept."))
            else:
                peaks.sort(key=lambda p: -(p[0] if p[0] is not None else -1e9))
                ruler = QgsDistanceArea()
                ruler.setSourceCrs(src.sourceCrs(), context.transformContext())
                ruler.setEllipsoid("WGS84")
                kept = []
                for p in peaks:
                    if feedback.isCanceled():
                        return {}
                    here = p[2].geometry().centroid().asPoint()
                    if all(ruler.measureLine(here, q) >= apart * 1000 for q in (k[1] for k in kept)):
                        kept.append((p, here))
                feedback.pushInfo(self.tr("Kept {} of {} peaks.").format(len(kept), len(peaks)))
                peaks = [k[0] for k in kept]
        if not peaks:
            raise QgsProcessingException(self.tr("No peaks left to label. Check the name field and the filters."))

        fields = QgsFields(src.fields())
        for n, t in (("peak_name", TEXT), ("peak_txt", TEXT), ("peak_h", REAL)):
            if fields.indexOf(n) < 0:
                fields.append(QgsField(n, t))
        sink, dest = self.parameterAsSink(parameters, self.OUTPUT, context, fields, src.wkbType(), src.sourceCrs())
        if sink is None:
            raise QgsProcessingException(self.invalidSinkError(parameters, self.OUTPUT))
        upper = yes(self.UPPER)
        for i, (h, title, f) in enumerate(peaks):
            if feedback.isCanceled():
                return {}
            g = QgsFeature(fields)
            g.setGeometry(f.geometry())
            for fld in src.fields():
                g[fld.name()] = f[fld.name()]
            g["peak_name"] = title.upper() if upper else title
            g["peak_h"] = h
            g["peak_txt"] = None if h is None else f"{h:,.0f} {unit}".strip()
            sink.addFeature(g, QgsFeatureSink.Flag.FastInsert)
            feedback.setProgress(100 * (i + 1) / len(peaks))
        del sink                               # writes everything before the layer is styled

        font = text(self.FONT).strip()
        try:
            installed = set(QFontDatabase().families())
        except TypeError:                      # Qt 6
            installed = set(QFontDatabase.families())
        if font and font not in installed:
            feedback.pushWarning(self.tr("Font '{}' is not installed; choosing another.").format(font))
            font = ""
        font = font or next((x for x in FONTS if x in installed), QFont().family())
        feedback.pushInfo(self.tr("Font: {}").format(font))

        # keep a reference, or Python deletes the styler before QGIS calls it
        self.styler = LabelStyler(dict(
            font=font, name_size=num(self.NAME_SIZE), height_size=num(self.HEIGHT_SIZE),
            spacing=num(self.SPACING), flat=num(self.FLAT), symbol=num(self.SYMBOL),
            color=self.parameterAsColor(parameters, self.COLOR, context),
            halo=self.parameterAsColor(parameters, self.HALO, context), halo_size=num(self.HALO_SIZE),
            has_height=bool(height_field), under_name=self.parameterAsEnum(parameters, self.POS, context) == 1,
            overlap=yes(self.OVERLAP)))
        LabelMountainPeaks._keep = self.styler
        if context.willLoadLayerOnCompletion(dest):
            context.layerToLoadOnCompletionDetails(dest).setPostProcessor(self.styler)
        return {self.OUTPUT: dest}
