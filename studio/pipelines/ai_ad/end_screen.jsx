// CTA end screen for the AI product ad. Reusable: everything comes from a JSON file, so a new ad only changes the data.
// Run through ae_run.py (it sets AI_AD_CFG to the JSON path and saves/reads the result), not directly.
//
// end_screen.json:
// { "out_aep": "/abs/work/graphics/end_screen.aep", "duration": 4,
//   "product_image": "/abs/work/product/product_1.png", "logo": "/abs/work/product/logo.png" | "",
//   "name": "SampleBrand Steel Bottle", "offer": "Rs 599 only", "cta": "Shop now", "ai_label": true,
//   "colors": { "bg": "#101326", "accent": "#F6C453", "accent_text": "#23264F", "cta_bg": "#E8505B", "text": "#FFFFFF" } }
//
// House rules: every text line is its own layer in the main comp (no text precomps); offer = navy Castoro on a tilted gold
// box (box-highlight style); glows are solids with feathered elliptical masks (never blurred shapes); IG safe zone:
// nothing below y 1500, right 140 px, top 220 px. ES3 only: no JSON object, no reserved words like `float`.

(function () {
    var cfgFile = new File(AI_AD_CFG);
    cfgFile.encoding = "UTF-8";
    cfgFile.open("r");
    var C = eval("(" + cfgFile.read() + ")");
    cfgFile.close();

    var W = 1080, H = 1920, FPS = 30, DUR = C.duration || 4;
    var col = C.colors || {};
    function rgb(hex, dflt) {
        var h = String(hex || dflt).replace("#", "");
        return [parseInt(h.substr(0, 2), 16) / 255, parseInt(h.substr(2, 2), 16) / 255, parseInt(h.substr(4, 2), 16) / 255];
    }
    var BG = rgb(col.bg, "#101326"), ACC = rgb(col.accent, "#F6C453"), ACCT = rgb(col.accent_text, "#23264F");
    var CTAB = rgb(col.cta_bg, "#E8505B"), TXT = rgb(col.text, "#FFFFFF");

    // Shared AE instance: never discard another job's unsaved work.
    if (app.project && app.project.dirty) {
        return "ABORT: the open AE project has unsaved changes (" + (app.project.file ? app.project.file.fsName : "untitled") +
            "). Ask the editor to save it first.";
    }
    app.newProject();
    var comp = app.project.items.addComp("END_SCREEN", W, H, 1, DUR, FPS);
    comp.bgColor = BG;

    function ease(prop) {
        for (var k = 1; k <= prop.numKeys; k++) {
            for (var n = 1; n <= 3; n++) {
                var e = [];
                for (var j = 0; j < n; j++) e.push(new KeyframeEase(0, 80));
                try { prop.setTemporalEaseAtKey(k, e, e); break; } catch (err) { }
            }
        }
    }
    function keys(prop, times, values) {
        for (var i = 0; i < times.length; i++) prop.setValueAtTime(times[i], values[i]);
        ease(prop);
    }
    function fadeIn(layer, t) {
        keys(layer.transform.opacity, [t, t + 0.3], [0, 100]);
    }
    function centerAnchor(layer) {
        var r = layer.sourceRectAtTime(DUR - 0.01, false);
        layer.transform.anchorPoint.setValue([r.left + r.width / 2, r.top + r.height / 2]);
    }
    function text(str, font, size, color, x, y, t) {
        var L = comp.layers.addText(str);
        var src = L.property("Source Text");
        var td = src.value;
        td.resetCharStyle();
        td.font = font;
        td.fontSize = size;
        td.fillColor = color;
        td.applyFill = true;
        td.applyStroke = false;
        td.justification = ParagraphJustification.CENTER_JUSTIFY;
        src.setValue(td);
        centerAnchor(L);
        L.transform.position.setValue([x, y]);
        keys(L.transform.position, [t, t + 0.45], [[x, y + 40], [x, y]]);
        fadeIn(L, t);
        return L;
    }
    function box(name, w, h, round, color, x, y) {
        var L = comp.layers.addShape();
        L.name = name;
        var g = L.property("Contents").addProperty("ADBE Vector Group");
        var rect = g.property("Contents").addProperty("ADBE Vector Shape - Rect");
        rect.property("ADBE Vector Rect Size").setValue([w, h]);
        rect.property("ADBE Vector Rect Roundness").setValue(round);
        var fill = g.property("Contents").addProperty("ADBE Vector Graphic - Fill");
        fill.property("ADBE Vector Fill Color").setValue(color);
        L.transform.position.setValue([x, y]);
        return L;
    }
    function softDisc(name, color, x, y, w, h, feather, opacity) {
        var S = comp.layers.addSolid(color, name, Math.round(w + 2 * feather), Math.round(h + 2 * feather), 1, DUR);
        var m = S.Masks.addProperty("ADBE Mask Atom");
        var sh = new Shape();
        var cx = (w + 2 * feather) / 2, cy = (h + 2 * feather) / 2, rx = w / 2, ry = h / 2, k = 0.5523;
        sh.vertices = [[cx, cy - ry], [cx + rx, cy], [cx, cy + ry], [cx - rx, cy]];
        sh.inTangents = [[-rx * k, 0], [0, -ry * k], [rx * k, 0], [0, ry * k]];
        sh.outTangents = [[rx * k, 0], [0, ry * k], [-rx * k, 0], [0, -ry * k]];
        sh.closed = true;
        m.property("ADBE Mask Shape").setValue(sh);
        m.property("ADBE Mask Feather").setValue([feather, feather]);
        S.transform.position.setValue([x, y]);
        S.transform.opacity.setValue(opacity);
        return S;
    }
    function footage(path) {
        var f = new File(path);
        if (!f.exists) return null;
        return app.project.importFile(new ImportOptions(f));
    }

    // 1. glow behind the product (layers stack top-first, so add bottom layers first and move them down later)
    var glow = softDisc("Glow", ACC, W / 2, 700, 760, 760, 180, 28);

    // 2. product
    var prodItem = footage(C.product_image);
    var prod = null;
    if (prodItem) {
        prod = comp.layers.add(prodItem);
        prod.name = "Product";
        var sc = Math.min(780 / prodItem.width, 760 / prodItem.height) * 100;
        prod.transform.position.setValue([W / 2, 700]);
        keys(prod.transform.scale, [0, 0.5], [[sc * 0.86, sc * 0.86], [sc, sc]]);
        fadeIn(prod, 0);
        var ds = prod.property("Effects").addProperty("ADBE Drop Shadow");
        ds.property("ADBE Drop Shadow-0002").setValue(45); // opacity
        ds.property("ADBE Drop Shadow-0004").setValue(30); // distance
        ds.property("ADBE Drop Shadow-0005").setValue(60); // softness
    }

    // 3. logo, top right inside the safe zone
    if (C.logo) {
        var logoItem = footage(C.logo);
        if (logoItem) {
            var logo = comp.layers.add(logoItem);
            logo.name = "Logo";
            var ls = Math.min(200 / logoItem.width, 110 / logoItem.height) * 100;
            logo.transform.scale.setValue([ls, ls]);
            logo.transform.position.setValue([W - 140 - 110, 290]);
            keys(logo.transform.opacity, [0.2, 0.5], [0, 85]);
        }
    }

    // 4. product name
    var nameL = text(C.name || "", "Montserrat-Bold", 60, TXT, W / 2, 1150, 0.35);
    nameL.name = "TXT_name";

    // 5. offer: navy Castoro on a gold box tilted -2 degrees; box wipes in on scale X
    if (C.offer) {
        var offerT = text(C.offer, "Castoro-Medium", 74, ACCT, W / 2, 1262, 0.6);
        offerT.name = "TXT_offer";
        var r = offerT.sourceRectAtTime(DUR - 0.01, false);
        var ob = box("BOX_offer", r.width + 70, r.height + 34, 14, ACC, W / 2, 1262);
        ob.moveAfter(offerT);
        ob.transform.property("ADBE Rotate Z").setValue(-2);
        offerT.transform.property("ADBE Rotate Z").setValue(-2);
        keys(ob.transform.scale, [0.5, 0.8], [[0, 100], [100, 100]]);
    }

    // 6. CTA pill with a gentle pulse after it lands
    var ctaT = text(C.cta || "Shop now", "Montserrat-Bold", 52, TXT, W / 2, 1392, 0.9);
    ctaT.name = "TXT_cta";
    var cr = ctaT.sourceRectAtTime(DUR - 0.01, false);
    var cb = box("BOX_cta", cr.width + 110, cr.height + 44, 24, CTAB, W / 2, 1392);
    cb.moveAfter(ctaT);
    fadeIn(cb, 0.9);
    keys(cb.transform.scale, [0.9, 1.2], [[70, 70], [100, 100]]);
    var pulse = "t0 = 1.4; (time > t0) ? value * (1 + 0.035 * Math.sin((time - t0) * 6.3)) : value";
    cb.transform.scale.expression = pulse;
    ctaT.transform.scale.expression = pulse;

    // 7. optional AI disclosure, small, above the bottom safe line
    if (C.ai_label) {
        var ai = text("AI-generated content", "Montserrat-Medium", 24, TXT, W / 2, 1478, 1.0);
        ai.name = "TXT_ai_label";
        keys(ai.transform.opacity, [1.0, 1.3], [0, 70]);
    }

    glow.moveToEnd();

    var out = new File(C.out_aep);
    app.project.save(out);
    return "ok " + out.fsName + " layers=" + comp.numLayers;
})();
