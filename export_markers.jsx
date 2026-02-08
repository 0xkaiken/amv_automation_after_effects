// export_markers.jsx
// After Effects Marker Export Script
// Exports timeline markers to JSON for Python consumption

(function() {
    // Constants
    var FPS = 23.976;
    var DEFAULT_DURATION = 1.0;
    // Set this to your project folder, or leave empty to save next to the .aep file
    var BASE_OUTPUT_FOLDER = "";

    // JSON Polyfill for ExtendScript (doesn't have native JSON)
    var JSON = JSON || {};

    JSON.stringify = function(obj, replacer, space) {
        var indent = "";
        var gap = "";

        if (typeof space === "number") {
            for (var i = 0; i < space; i++) {
                gap += " ";
            }
        } else if (typeof space === "string") {
            gap = space;
        }

        return stringifyValue(obj, "");

        function stringifyValue(value, currentIndent) {
            if (value === null) {
                return "null";
            }

            var type = typeof value;

            if (type === "undefined") {
                return undefined;
            }

            if (type === "boolean") {
                return value ? "true" : "false";
            }

            if (type === "number") {
                if (isFinite(value)) {
                    return String(value);
                }
                return "null";
            }

            if (type === "string") {
                return quoteString(value);
            }

            if (type === "object") {
                if (value instanceof Array) {
                    return stringifyArray(value, currentIndent);
                }
                return stringifyObject(value, currentIndent);
            }

            return undefined;
        }

        function quoteString(str) {
            var escaped = str.replace(/\\/g, "\\\\")
                             .replace(/"/g, '\\"')
                             .replace(/\n/g, "\\n")
                             .replace(/\r/g, "\\r")
                             .replace(/\t/g, "\\t");
            return '"' + escaped + '"';
        }

        function stringifyArray(arr, currentIndent) {
            if (arr.length === 0) {
                return "[]";
            }

            var nextIndent = currentIndent + gap;
            var items = [];

            for (var i = 0; i < arr.length; i++) {
                var val = stringifyValue(arr[i], nextIndent);
                if (val === undefined) {
                    val = "null";
                }
                items.push(val);
            }

            if (gap) {
                return "[\n" + nextIndent + items.join(",\n" + nextIndent) + "\n" + currentIndent + "]";
            }
            return "[" + items.join(",") + "]";
        }

        function stringifyObject(obj, currentIndent) {
            var keys = [];
            for (var key in obj) {
                if (obj.hasOwnProperty(key)) {
                    keys.push(key);
                }
            }

            if (keys.length === 0) {
                return "{}";
            }

            var nextIndent = currentIndent + gap;
            var items = [];

            for (var i = 0; i < keys.length; i++) {
                var key = keys[i];
                var val = stringifyValue(obj[key], nextIndent);
                if (val !== undefined) {
                    items.push(quoteString(key) + (gap ? ": " : ":") + val);
                }
            }

            if (gap) {
                return "{\n" + nextIndent + items.join(",\n" + nextIndent) + "\n" + currentIndent + "}";
            }
            return "{" + items.join(",") + "}";
        }
    };

    // Main execution
    main();

    function main() {
        try {
            // 1. Get active composition
            var comp = app.project.activeItem;

            if (!comp || !(comp instanceof CompItem)) {
                alert("Error: Please open a composition first.");
                return;
            }

            // 2. Collect markers (comp or layer)
            var markers = getMarkers(comp);

            if (markers.length === 0) {
                alert("No markers found in the composition or selected layer.");
                return;
            }

            // 3. Sort by time and calculate durations
            markers = calculateDurations(markers, DEFAULT_DURATION);

            // 4. Round values for cleaner output
            for (var i = 0; i < markers.length; i++) {
                markers[i].start_time = roundToFourDecimals(markers[i].start_time);
                markers[i].duration = roundToFourDecimals(markers[i].duration);
            }

            // 5. Get project name for output filename
            var projectName = "untitled";
            var outputFolder = BASE_OUTPUT_FOLDER;
            if (app.project.file) {
                projectName = app.project.file.name.replace(/\.aep$/i, "");
                if (!outputFolder) {
                    outputFolder = app.project.file.parent.fsName + "/";
                }
            }
            var outputPath = outputFolder + projectName + "_markers.json";

            // 6. Build JSON structure
            var data = {
                markers: markers,
                metadata: {
                    comp_name: comp.name,
                    project_name: projectName,
                    fps: FPS,
                    total_markers: markers.length,
                    exported_at: getISOTimestamp()
                }
            };

            // 7. Write file
            writeJSON(data, outputPath);

            // 8. Show success alert
            alert("Success!\n\nExported " + markers.length + " markers to:\n" + outputPath);

        } catch (e) {
            alert("Error: " + e.toString());
        }
    }

    function getMarkers(comp) {
        var markers = [];

        // Try comp markers first
        if (comp.markerProperty && comp.markerProperty.numKeys > 0) {
            for (var i = 1; i <= comp.markerProperty.numKeys; i++) {
                var time = comp.markerProperty.keyTime(i);
                var value = comp.markerProperty.keyValue(i);
                markers.push({
                    name: value.comment || String(i),
                    start_time: time
                });
            }
        }
        // Fallback to active layer if no comp markers
        else if (comp.selectedLayers.length > 0) {
            var layer = comp.selectedLayers[0];
            var markerProp = layer.property("Marker");

            if (markerProp && markerProp.numKeys > 0) {
                for (var i = 1; i <= markerProp.numKeys; i++) {
                    var time = markerProp.keyTime(i);
                    var value = markerProp.keyValue(i);
                    markers.push({
                        name: value.comment || String(i),
                        start_time: time
                    });
                }
            }
        }

        return markers;
    }

    function calculateDurations(markers, defaultDuration) {
        // Sort by time
        markers.sort(function(a, b) {
            return a.start_time - b.start_time;
        });

        // Calculate durations (time to next marker)
        for (var i = 0; i < markers.length; i++) {
            if (i < markers.length - 1) {
                markers[i].duration = markers[i + 1].start_time - markers[i].start_time;
            } else {
                markers[i].duration = defaultDuration; // Last marker gets default
            }
        }

        return markers;
    }

    function roundToFourDecimals(num) {
        return Math.round(num * 10000) / 10000;
    }

    function getISOTimestamp() {
        var now = new Date();
        var year = now.getFullYear();
        var month = padZero(now.getMonth() + 1);
        var day = padZero(now.getDate());
        var hours = padZero(now.getHours());
        var minutes = padZero(now.getMinutes());
        var seconds = padZero(now.getSeconds());

        return year + "-" + month + "-" + day + "T" + hours + ":" + minutes + ":" + seconds;
    }

    function padZero(num) {
        return num < 10 ? "0" + num : String(num);
    }

    function writeJSON(data, filePath) {
        // Decode path for special characters (Turkish İŞ etc.)
        var decodedPath = Folder.decode(filePath);

        // Extract folder path
        var folderPath = decodedPath.replace(/[^\\\/]+$/, "");
        var folder = new Folder(folderPath);

        if (!folder.exists) {
            folder.create();
        }

        var file = new File(decodedPath);
        file.encoding = "UTF-8";

        if (file.open("w")) {
            file.write(JSON.stringify(data, null, 2));
            file.close();
        } else {
            throw new Error("Could not open file for writing: " + decodedPath);
        }
    }

})();
