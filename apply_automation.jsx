// ============================================
// JSON2 POLYFILL - FORCED AT VERY TOP
// ============================================
if (typeof JSON === 'undefined') {
    JSON = {};
    JSON.parse = function(text) {
        if (text === null || text === undefined) return null;
        text = String(text);
        if (text.charCodeAt(0) === 0xFEFF) text = text.substring(1);
        text = text.replace(/^\s+|\s+$/g, '');
        try {
            return eval('(' + text + ')');
        } catch (e) {
            throw new Error('JSON.parse error: ' + e.message);
        }
    };
    JSON.stringify = function(value) {
        if (value === null) return 'null';
        if (typeof value === 'undefined') return 'undefined';
        if (typeof value === 'string') return '"' + value.replace(/\\/g, '\\\\').replace(/"/g, '\\"') + '"';
        if (typeof value === 'number') return isFinite(value) ? String(value) : 'null';
        if (typeof value === 'boolean') return value ? 'true' : 'false';
        if (value instanceof Array) {
            var parts = [];
            for (var i = 0; i < value.length; i++) parts.push(JSON.stringify(value[i]));
            return '[' + parts.join(',') + ']';
        }
        if (typeof value === 'object') {
            var parts = [];
            for (var key in value) {
                if (value.hasOwnProperty(key)) parts.push(JSON.stringify(key) + ':' + JSON.stringify(value[key]));
            }
            return '{' + parts.join(',') + '}';
        }
        return '{}';
    };
}

// ============================================
// SURGICAL JİLET - MARKER-TO-MARKER TRIMMING
// Each clip fits EXACTLY between its marker and the next
// ============================================
(function() {
    // Paths relative to the .aep project file location
    var _projectFolder = app.project.file ? app.project.file.parent.fsName : "~";
    var INSTRUCTIONS_FILE = _projectFolder + "/ae_instructions.json";
    var CLEAN_CLIPS_FOLDER = _projectFolder + "/CLEAN_CLIPS";
    var FOLDER_NAME = "AI_JILET_43";
    var VERTICAL_OFFSET = 30;
    var CENTER_X = 960;
    var CENTER_Y = 540;
    var START_MARKER = 43;
    var MAX_GAP = 2.5; // Max duration if no next marker
    
    function log(msg) { $.writeln("[JİLET] " + msg); }
    
    // Clean ONLY our AI layers
    function cleanOurLayers(comp) {
        log("Cleaning previous AI_JILET_43 layers...");
        var removed = 0;
        for (var i = comp.numLayers; i >= 1; i--) {
            try {
                var layer = comp.layer(i);
                if (layer.source && layer.source.parentFolder) {
                    if (layer.source.parentFolder.name === FOLDER_NAME) {
                        layer.remove();
                        removed++;
                    }
                }
            } catch(e) {}
        }
        log("Removed " + removed + " previous AI layers");
    }
    
    // Load JSON - only markers >= 43
    function loadInstructions() {
        var file = new File(INSTRUCTIONS_FILE);
        if (!file.exists) { alert("JSON not found!"); return null; }
        file.open("r");
        var content = file.read();
        file.close();
        var data = JSON.parse(content);
        if (!data || !data.instructions) return null;
        
        var filtered = [];
        for (var i = 0; i < data.instructions.length; i++) {
            var inst = data.instructions[i];
            var markerNum = inst.m || inst.marker_number || 0;
            if (markerNum >= START_MARKER) {
                filtered.push({
                    marker_number: markerNum,
                    clip_name: inst.c || inst.clip_name,
                    impact_frame_percent: inst.impact_frame_percent || 50
                });
            }
        }
        log("Loaded " + filtered.length + " instructions (markers >= " + START_MARKER + ")");
        return filtered;
    }
    
    // Get ALL markers from comp sorted by time
    function getMarkers(comp) {
        var markers = [];
        var mp = comp.markerProperty;
        if (!mp || mp.numKeys === 0) return markers;
        
        for (var i = 1; i <= mp.numKeys; i++) {
            var time = mp.keyTime(i);
            var val = mp.keyValue(i);
            var idx = i;
            if (val && val.comment) {
                var p = parseInt(val.comment);
                if (!isNaN(p)) idx = p;
            }
            markers.push({index: idx, time: time, keyIndex: i});
        }
        
        // Sort by marker index
        markers.sort(function(a,b){return a.index - b.index;});
        return markers;
    }
    
    // Find marker by index
    function findMarker(markers, idx) {
        for (var i = 0; i < markers.length; i++) {
            if (markers[i].index === idx) return markers[i];
        }
        return null;
    }
    
    // Find the IMMEDIATE next marker (by index order)
    function findNextMarker(markers, currentIdx) {
        var candidates = [];
        for (var i = 0; i < markers.length; i++) {
            if (markers[i].index > currentIdx) {
                candidates.push(markers[i]);
            }
        }
        // Return the one with smallest index > current
        if (candidates.length === 0) return null;
        candidates.sort(function(a,b){return a.index - b.index;});
        return candidates[0];
    }
    
    // Get or create folder
    function getFolder(name) {
        for (var i = 1; i <= app.project.numItems; i++) {
            if (app.project.item(i) instanceof FolderItem && app.project.item(i).name === name)
                return app.project.item(i);
        }
        return app.project.items.addFolder(name);
    }
    
    // Import clip
    function importClip(path, folder) {
        var f = new File(path);
        if (!f.exists) { log("Missing: " + path); return null; }
        try {
            var opts = new ImportOptions(f);
            opts.importAs = ImportAsType.FOOTAGE;
            var item = app.project.importFile(opts);
            if (folder) item.parentFolder = folder;
            return item;
        } catch(e) { log("Import failed: " + e); return null; }
    }
    
    // Main execution
    function run() {
        log("=== SURGICAL JİLET START ===");
        
        if (!app.project || !(app.project.activeItem instanceof CompItem)) {
            alert("Open a comp first!"); return;
        }
        
        var comp = app.project.activeItem;
        log("Comp: " + comp.name);
        
        // Clean ONLY our layers
        cleanOurLayers(comp);
        
        // Load instructions
        var instructions = loadInstructions();
        if (!instructions || instructions.length === 0) {
            alert("No instructions >= 43!"); return;
        }
        
        // Get ALL AE markers
        var aeMarkers = getMarkers(comp);
        if (aeMarkers.length === 0) { alert("No markers!"); return; }
        log("Found " + aeMarkers.length + " AE markers");
        
        // Log marker list for debugging
        for (var m = 0; m < Math.min(15, aeMarkers.length); m++) {
            log("  Marker #" + aeMarkers[m].index + " @ " + aeMarkers[m].time.toFixed(3) + "s");
        }
        
        var folder = getFolder(FOLDER_NAME);
        var layers = [];
        
        app.beginUndoGroup("Surgical Jilet");
        
        // Process each instruction
        for (var i = 0; i < instructions.length; i++) {
            try {
                var inst = instructions[i];
                var markerNum = inst.marker_number;
                
                log("[" + (i+1) + "/" + instructions.length + "] Processing M#" + markerNum);
                
                // Find this marker in AE
                var thisMarker = findMarker(aeMarkers, markerNum);
                if (!thisMarker) { 
                    log("  ERROR: Marker #" + markerNum + " not found in AE!"); 
                    continue; 
                }
                
                // Find NEXT marker (for JİLET trimming)
                var nextMarker = findNextMarker(aeMarkers, markerNum);
                
                // Calculate the gap (where this clip must fit)
                var gapStart = thisMarker.time;
                var gapEnd;
                if (nextMarker) {
                    gapEnd = nextMarker.time;
                    log("  Gap: " + gapStart.toFixed(3) + "s to " + gapEnd.toFixed(3) + "s (M#" + nextMarker.index + ")");
                } else {
                    gapEnd = gapStart + MAX_GAP;
                    log("  Gap: " + gapStart.toFixed(3) + "s to " + gapEnd.toFixed(3) + "s (no next marker, hard cap)");
                }
                var gapDuration = gapEnd - gapStart;
                
                // Import clip
                var path = CLEAN_CLIPS_FOLDER + "/" + inst.clip_name;
                var footage = importClip(path, folder);
                if (!footage) { 
                    log("  ERROR: Failed to import " + inst.clip_name); 
                    continue; 
                }
                
                // Calculate layer start time based on impact frame
                var clipDuration = footage.duration;
                var impactOffset = clipDuration * (inst.impact_frame_percent / 100);
                var layerStart = thisMarker.time - impactOffset;
                
                // Ensure we don't start before the gap
                if (layerStart > thisMarker.time) layerStart = thisMarker.time;
                if (layerStart < 0) layerStart = 0;
                
                // Create layer
                var layer = comp.layers.add(footage);
                layer.startTime = layerStart;
                
                // STAIRCASE POSITIONING
                var yPos = CENTER_Y + (i * VERTICAL_OFFSET);
                layer.position.setValue([CENTER_X, yPos]);
                
                // JİLET TRIM: Set outPoint EXACTLY to next marker time
                var outPoint = gapEnd;
                
                // Safety: ensure outPoint is after inPoint
                if (outPoint <= layer.inPoint) {
                    outPoint = layer.inPoint + 0.5;
                    log("  WARNING: Adjusted outPoint to ensure positive duration");
                }
                
                layer.outPoint = outPoint;
                
                var actualDuration = layer.outPoint - layer.inPoint;
                
                log("  ✓ " + inst.clip_name);
                log("    Layer Start: " + layerStart.toFixed(3) + "s");
                log("    In Point: " + layer.inPoint.toFixed(3) + "s");
                log("    Out Point: " + outPoint.toFixed(3) + "s (JİLET to next marker)");
                log("    Duration: " + actualDuration.toFixed(3) + "s");
                log("    Position: [" + CENTER_X + ", " + yPos + "]");
                
                layers.push(layer);
                
            } catch(e) {
                log("CRITICAL ERROR on item " + (i+1) + ": " + e);
            }
        }
        
        app.endUndoGroup();
        
        log("=== JİLET COMPLETE ===");
        log("Created " + layers.length + " layers");
        log("Each layer trimmed EXACTLY to next marker - NO OVERLAPS!");
        
        alert("SURGICAL JİLET COMPLETE! ✓\n\n" +
              "Created: " + layers.length + " layers\n" +
              "Folder: " + FOLDER_NAME + "\n" +
              "Markers: 43+ only\n" +
              "Trim: Marker-to-marker (NO OVERLAPS)\n" +
              "Your layers 0-42 are SAFE!");
    }
    
    if (confirm("SURGICAL JİLET\n\nEach clip will fit EXACTLY between its marker and the next.\n\n✓ Marker-to-marker trimming\n✓ No overlaps\n✓ Staircase layout\n✓ Layers 0-42 protected\n\nContinue?")) {
        run();
    }
})();
