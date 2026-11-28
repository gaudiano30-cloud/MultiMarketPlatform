/*
 * Full-screen control for the analysis charts.
 *
 * The browser Fullscreen API needs the DOM element itself, which a Dash
 * callback cannot reach. Event delegation on the document keeps this working
 * for charts that Dash creates after the page has loaded.
 *
 * Plotly keeps the chart height inside the figure layout, so stretching the
 * container with CSS leaves the figure at its authored height on the way in
 * and at whatever the browser last measured on the way out. The height is
 * therefore changed through Plotly itself and the original value restored on
 * exit, which returns the chart to exactly its previous state.
 */
(function () {
    "use strict";

    var FOOTPRINT = 170;      // header, panel padding and modebar
    var active = null;        // panel currently shown full screen
    var heights = [];         // authored chart heights, captured before resizing

    function plotsIn(panel) {
        return Array.prototype.slice.call(panel.querySelectorAll(".js-plotly-plot"));
    }

    // Dash does not copy the figure height onto gd.layout, so the value that
    // is actually in force has to be read from the computed layout.
    function currentHeight(plot) {
        if (plot.layout && plot.layout.height) {
            return plot.layout.height;
        }
        if (plot._fullLayout && plot._fullLayout.height) {
            return plot._fullLayout.height;
        }
        return null;
    }

    function resize(plot, height) {
        if (!window.Plotly) {
            return;
        }
        if (height && typeof window.Plotly.relayout === "function") {
            window.Plotly.relayout(plot, {height: height});
        }
        // Width is not stored in the layout, so Plotly keeps the one it
        // measured before the panel changed size and the chart ends up
        // pinned to the left. Plots.resize re-measures the container.
        if (window.Plotly.Plots && typeof window.Plotly.Plots.resize === "function") {
            window.setTimeout(function () {
                window.Plotly.Plots.resize(plot);
            }, 60);
        }
    }

    document.addEventListener("click", function (event) {
        var button = event.target.closest(".mfe-chart-fullscreen");
        if (!button) {
            return;
        }
        var panel = button.closest(".mfe-chart-panel");
        if (!panel) {
            return;
        }
        if (document.fullscreenElement) {
            document.exitFullscreen();
            return;
        }
        if (!panel.requestFullscreen) {
            return;
        }
        active = panel;
        // Remember the authored heights, not the elements: React may replace
        // the chart nodes while the panel is being resized, which would leave
        // a stored reference pointing at a detached div that Plotly ignores.
        heights = plotsIn(panel).map(currentHeight);
        panel.requestFullscreen().catch(function () {
            active = null;
            heights = [];
        });
    });

    document.addEventListener("fullscreenchange", function () {
        if (!active) {
            return;
        }
        var panel = active;
        if (document.fullscreenElement === panel) {
            var tall = Math.max(320, window.innerHeight - FOOTPRINT);
            plotsIn(panel).forEach(function (plot) {
                resize(plot, tall);
            });
            return;
        }
        // Back to normal: re-query the charts and put each one back to the
        // height its figure was built with.
        plotsIn(panel).forEach(function (plot, index) {
            resize(plot, heights[index]);
        });
        active = null;
        heights = [];
    });
}());
