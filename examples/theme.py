"""One dark look for every example chart, sized for a projector."""

SURFACE = "#191919"
TEXT = "#efefef"
MUTED = "#9c9c9c"
GRID = "#2e2e2e"
BLUE, ORANGE, AQUA = "#338ced", "#e76624", "#00a888"

FONT = "system-ui, -apple-system, 'Segoe UI', sans-serif"


def themed(chart):
    return (
        chart.configure(background=SURFACE, font=FONT)
        .configure_view(stroke=None, fill=SURFACE)
        .configure_axis(labelColor=MUTED, titleColor=MUTED, gridColor=GRID, domainColor=GRID,
                        tickColor=GRID, labelFontSize=13, titleFontSize=13, titleFontWeight="normal")
        .configure_header(labelColor=TEXT, titleColor=MUTED, labelFontSize=15, titleFontSize=13)
        .configure_legend(labelColor=TEXT, titleColor=MUTED, labelFontSize=14, titleFontSize=13,
                          titleFontWeight="normal", symbolSize=120, orient="top")
        .configure_text(color=TEXT)
    )
