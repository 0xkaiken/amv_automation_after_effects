// ============================================
// AMV CLIP AUTOMATOR - Interval Based Layout
// ============================================
// Marker 43'ten baslayarak klipleri yerlestirir
// MEVCUT KATMANLARA DOKUNMAZ!
// ============================================

(function() {
    
    // ========== CONFIGURATION ==========
    // Paths relative to the .aep project file location
    var _projectFolder = app.project.file ? app.project.file.parent.fsName : "~";
    var CLIPS_FOLDER = _projectFolder + "/CLEAN_CLIPS/";
    var JSON_PATH = _projectFolder + "/ae_instructions.json";
    var MARKERS_PATH = _projectFolder + "/ae_markers.json";
    
    // ========== UTILITIES ==========
    
    // JSON Parser (ExtendScript has no native JSON)
    function parseJSON(str) {
        try {
            return eval('(' + str + ')');
        } catch(e) {
            alert("JSON Parse Error: " + e.toString());
            return null;
        }
    }
    
    // Read file content
    function readFile(path) {
        var f = new File(path);
        if (!f.exists) {
            alert("Dosya bulunamadi:\n" + path);
            return null;
        }
        f.encoding = "UTF-8";
        f.open("r");
        var content = f.read();
        f.close();
        return content;
    }
    
    // Import footage item
    function importClip(filePath) {
        var f = new File(filePath);
        if (!f.exists) {
            return null;
        }
        
        // Check if already imported in project
        for (var i = 1; i <= app.project.numItems; i++) {
            var item = app.project.item(i);
            if (item instanceof FootageItem && item.file && item.file.fsName === f.fsName) {
                return item;
            }
        }
        
        // Import new
        var io = new ImportOptions(f);
        return app.project.importFile(io);
    }
    
    // ========== MAIN ==========
    
    // Check active comp
    var comp = app.project.activeItem;
    if (!comp || !(comp instanceof CompItem)) {
        alert("Lutfen once bir kompozisyon secin!");
        return;
    }
    
    // Read JSON files
    var instructionsContent = readFile(JSON_PATH);
    var markersContent = readFile(MARKERS_PATH);
    
    if (!instructionsContent || !markersContent) {
        return;
    }
    
    var data = parseJSON(instructionsContent);
    var markersData = parseJSON(markersContent);
    
    if (!data || !data.instructions) {
        alert("ae_instructions.json yapisi hatali!");
        return;
    }
    
    if (!markersData || !markersData.markers) {
        alert("ae_markers.json yapisi hatali!");
        return;
    }
    
    // Build markers lookup map (by marker number/name)
    var markersMap = {};
    for (var m = 0; m < markersData.markers.length; m++) {
        var marker = markersData.markers[m];
        var markerNum = parseInt(marker.name, 10);
        markersMap[markerNum] = {
            startTime: marker.start_time,
            duration: marker.duration
        };
    }
    
    var instructions = data.instructions;
    var totalClips = instructions.length;
    
    // ========== BEGIN UNDO GROUP ==========
    app.beginUndoGroup("AMV Clip Automator - Marker 43+");
    
    try {
        // =============================================
        // SILME YOK! MEVCUT KATMANLARA DOKUNMUYORUZ!
        // =============================================
        
        var existingLayers = comp.numLayers;
        $.writeln("Mevcut katman sayisi: " + existingLayers + " (korunuyor)");
        
        // ===== PLACE CLIPS (MARKER 43+) =====
        var placedCount = 0;
        var skippedCount = 0;
        var errorList = [];
        
        for (var i = 0; i < instructions.length; i++) {
            var inst = instructions[i];
            var markerNum = inst.marker_number;
            var clipName = inst.clip_name;
            var clipPath = CLIPS_FOLDER + clipName;
            
            // Get START time from current marker
            var startTime = inst.marker_time;
            
            // Get END time from NEXT marker in the actual markers list
            var nextMarkerNum = markerNum + 1;
            var endTime;
            
            // Find the next marker that exists
            while (nextMarkerNum <= 167 && !markersMap[nextMarkerNum]) {
                nextMarkerNum++;
            }
            
            if (markersMap[nextMarkerNum]) {
                endTime = markersMap[nextMarkerNum].startTime;
            } else {
                // Last marker (167) - use its end point
                var lastMarker = markersMap[167];
                if (lastMarker) {
                    endTime = lastMarker.startTime + lastMarker.duration;
                } else {
                    endTime = comp.duration;
                }
            }
            
            var clipDuration = endTime - startTime;
            
            // Import clip
            var footage = importClip(clipPath);
            if (!footage) {
                skippedCount++;
                errorList.push(clipName + " (dosya bulunamadi)");
                continue;
            }
            
            // Add layer to comp (goes to top by default)
            var layer = comp.layers.add(footage);
            
            // Position the layer:
            layer.startTime = startTime;  // Source frame 0 aligns with startTime
            layer.inPoint = startTime;    // Layer appears at startTime
            layer.outPoint = endTime;     // Layer ends at endTime (trimmed)
            
            // Move to bottom for staircase effect
            layer.moveToEnd();
            
            placedCount++;
            $.writeln((i+1) + "/" + totalClips + ": " + clipName + " -> Marker " + markerNum + " (" + startTime.toFixed(3) + "s - " + endTime.toFixed(3) + "s)");
        }
        
        // ===== REPORT =====
        var report = "TAMAMLANDI!\n\n";
        report += "Mevcut katmanlar: " + existingLayers + " (KORUNDU)\n";
        report += "Yeni yerlestirilen: " + placedCount + " klip\n";
        report += "Atlanan: " + skippedCount + " klip\n";
        
        if (errorList.length > 0) {
            report += "\nBulunamayan dosyalar:\n";
            for (var e = 0; e < Math.min(errorList.length, 10); e++) {
                report += "- " + errorList[e] + "\n";
            }
            if (errorList.length > 10) {
                report += "... ve " + (errorList.length - 10) + " dosya daha";
            }
        }
        
        alert(report);
        
    } catch(err) {
        alert("HATA!\n\n" + err.toString() + "\n\nSatir: " + err.line);
    }
    
    app.endUndoGroup();
    
})();
