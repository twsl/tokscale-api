"""Global theme styling matching the tweakcn "Black" shadcn theme.

Colors and tokens copied verbatim from
https://tweakcn.com/themes/cmkjubmo7000604jpa4iidt1u
"""

from nicegui import ui

NICEGUI_BRAND_COLORS = {
    "primary": "#ffffff",
    "secondary": "#2d2d2d",
    "accent": "#2d2d2d",
    "positive": "#347d39",
    "negative": "#e5484d",
    "warning": "#966600",
    "info": "#8ea7ff",
}

CHART_COLORS = ["#60a5fa", "#34d399", "#fb923c", "#22d3ee", "#f472b6", "#facc15", "#a3e635", "#818cf8"]
AGENT_COLORS = {
    "claude": "#fb923c",
    "claude code": "#fb923c",
    "codex": "#60a5fa",
    "codex cli": "#60a5fa",
    "gemini": "#34d399",
    "gemini cli": "#34d399",
    "grok": "#a78bfa",
    "grok build": "#a78bfa",
    "openclaw": "#22d3ee",
    "pi": "#2dd4bf",
    "omp": "#facc15",
    "oh my pi": "#facc15",
    "devin": "#818cf8",
    "devin cli": "#818cf8",
    "antigravity": "#f472b6",
    "antigravity cli": "#f472b6",
    "qwen": "#38bdf8",
    "copilot": "#f472b6",
    "copilot cli": "#f472b6",
    "copilot nes pandia": "#f472b6",
    "droid": "#94a3b8",
    "kimi": "#f87171",
    "zcode": "#a3e635",
    "other": "#a1a1aa",
}
CHART_TEXT_MUTED = "#71717a"
CHART_DARK_TEXT_MUTED = "#a1a1aa"
CHART_AXIS_LINE = "#d4d4d8"
CHART_DARK_AXIS_LINE = "#27272a"
CHART_SPLIT_LINE = "#e4e4e7"
CHART_DARK_SPLIT_LINE = "#1f2025"
TOKEN_MIX_COLORS = ["#60a5fa", "#34d399", "#ec4899", "#f59e0b", "#d4d4d8"]
HEATMAP_COLORS = {
    "Blue": ["#151922", "#18365b", "#1c4f8a", "#216bc0", "#4b9bff"],
    "Green": ["#151922", "#183f32", "#1b6545", "#23895b", "#42c783"],
    "Orange": ["#151922", "#5c3218", "#94501d", "#c86f21", "#f59e0b"],
}


def chart_color(index: int) -> str:
    return CHART_COLORS[index % len(CHART_COLORS)]


def agent_color(name: str) -> str:
    normalized = name.strip().lower()
    if normalized in AGENT_COLORS:
        return AGENT_COLORS[normalized]
    for prefix, color in AGENT_COLORS.items():
        if normalized.startswith(prefix):
            return color
    return CHART_COLORS[sum(ord(char) for char in normalized) % len(CHART_COLORS)]


THEME_CSS = """
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Nunito:wght@400;500;600;700;800&display=swap" rel="stylesheet">
<style>
:root {
    --background: oklch(0 0 0);
    --foreground: oklch(1 0 0);
    --card: oklch(0 0 0);
    --card-foreground: oklch(1 0 0);
    --popover: oklch(0 0 0);
    --popover-foreground: oklch(1 0 0);
    --primary: oklch(1 0 0);
    --primary-foreground: oklch(0 0 0);
    --secondary: oklch(0.1776 0 0);
    --secondary-foreground: oklch(1 0 0);
    --muted: oklch(0.1776 0 0);
    --muted-foreground: oklch(0.7090 0 0);
    --accent: oklch(0.1776 0 0);
    --accent-foreground: oklch(1 0 0);
    --destructive: oklch(0.6491 0.2386 33.1474);
    --destructive-foreground: oklch(1 0 0);
    --border: oklch(0.1776 0 0);
    --input: oklch(0.1776 0 0);
    --ring: oklch(0.1776 0 0);
    --chart-1: oklch(0.762 0.121 268.8807);
    --chart-2: oklch(0.5429 0.2366 268.4747);
    --chart-3: oklch(0.4787 0.2656 267.596);
    --chart-4: oklch(0.4303 0.2586 266.8914);
    --chart-5: oklch(0.3727 0.2109 269.7479);
    --sidebar: oklch(0.1776 0 0);
    --sidebar-foreground: oklch(1 0 0);
    --sidebar-primary: oklch(0.4333 0.2791 265.9524);
    --sidebar-primary-foreground: oklch(1 0 0);
    --sidebar-accent: oklch(0.1776 0 0);
    --sidebar-accent-foreground: oklch(1 0 0);
    --sidebar-border: oklch(0.1776 0 0);
    --sidebar-ring: oklch(0.1776 0 0);
    --font-sans: Nunito, ui-sans-serif, sans-serif, system-ui;
    --font-serif: ui-serif, Georgia, Cambria, "Times New Roman", Times, serif;
    --font-mono:
        ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono",
        "Courier New", monospace;
    --radius: 0.5rem;
    --shadow-x: -50px;
    --shadow-y: -50px;
    --shadow-blur: 0px;
    --shadow-spread: -50px;
    --shadow-opacity: 0;
    --shadow-color: oklch(0 0 0);
    --shadow-2xs: -50px -50px 0px -50px hsl(0 0% 0% / 0);
    --shadow-xs: -50px -50px 0px -50px hsl(0 0% 0% / 0);
    --shadow-sm:
        -50px -50px 0px -50px hsl(0 0% 0% / 0), -50px 1px 2px -51px hsl(0 0% 0% / 0);
    --shadow:
        -50px -50px 0px -50px hsl(0 0% 0% / 0), -50px 1px 2px -51px hsl(0 0% 0% / 0);
    --shadow-md:
        -50px -50px 0px -50px hsl(0 0% 0% / 0), -50px 2px 4px -51px hsl(0 0% 0% / 0);
    --shadow-lg:
        -50px -50px 0px -50px hsl(0 0% 0% / 0), -50px 4px 6px -51px hsl(0 0% 0% / 0);
    --shadow-xl:
        -50px -50px 0px -50px hsl(0 0% 0% / 0),
        -50px 8px 10px -51px hsl(0 0% 0% / 0);
    --shadow-2xl: -50px -50px 0px -50px hsl(0 0% 0% / 0);
    --tracking-normal: 0em;
    --spacing: 0.25rem;

    --color-background: var(--background);
    --color-foreground: var(--foreground);
    --color-card: var(--card);
    --color-card-foreground: var(--card-foreground);
    --color-popover: var(--popover);
    --color-popover-foreground: var(--popover-foreground);
    --color-primary: var(--primary);
    --color-primary-foreground: var(--primary-foreground);
    --color-secondary: var(--secondary);
    --color-secondary-foreground: var(--secondary-foreground);
    --color-muted: var(--muted);
    --color-muted-foreground: var(--muted-foreground);
    --color-accent: var(--accent);
    --color-accent-foreground: var(--accent-foreground);
    --color-destructive: var(--destructive);
    --color-destructive-foreground: var(--destructive-foreground);
    --color-border: var(--border);
    --color-input: var(--input);
    --color-ring: var(--ring);
    --color-chart-1: var(--chart-1);
    --color-chart-2: var(--chart-2);
    --color-chart-3: var(--chart-3);
    --color-chart-4: var(--chart-4);
    --color-chart-5: var(--chart-5);
    --color-sidebar: var(--sidebar);
    --color-sidebar-foreground: var(--sidebar-foreground);
    --color-sidebar-primary: var(--sidebar-primary);
    --color-sidebar-primary-foreground: var(--sidebar-primary-foreground);
    --color-sidebar-accent: var(--sidebar-accent);
    --color-sidebar-accent-foreground: var(--sidebar-accent-foreground);
    --color-sidebar-border: var(--sidebar-border);
    --color-sidebar-ring: var(--sidebar-ring);
    --radius-sm: calc(var(--radius) - 4px);
    --radius-md: calc(var(--radius) - 2px);
    --radius-lg: var(--radius);
    --radius-xl: calc(var(--radius) + 4px);

    --q-primary: var(--primary);
    --q-secondary: var(--secondary);
    --q-accent: var(--accent);
    --q-dark: var(--foreground);
    --q-dark-page: var(--background);
    --q-positive: rgb(52, 125, 57);
    --q-negative: var(--destructive);
    --q-info: var(--chart-1);
    --q-warning: rgb(150, 102, 0);
}

body.body--light {
    --background: oklch(1 0 0);
    --foreground: oklch(0.2138 0.0019 286.2347);
    --card: oklch(1 0 0);
    --card-foreground: oklch(0.2138 0.0019 286.2347);
    --popover: oklch(1 0 0);
    --popover-foreground: oklch(0.2138 0.0019 286.2347);
    --primary: oklch(0.2138 0.0019 286.2347);
    --primary-foreground: oklch(0.9851 0 0);
    --secondary: oklch(0.9702 0 0);
    --secondary-foreground: oklch(0.2138 0.0019 286.2347);
    --muted: oklch(0.9702 0 0);
    --muted-foreground: oklch(0.5555 0 0);
    --accent: oklch(0.9702 0 0);
    --accent-foreground: oklch(0.2138 0.0019 286.2347);
    --destructive: oklch(0.5406 0.2164 30.0696);
    --destructive-foreground: oklch(1 0 0);
    --border: oklch(0.9219 0 0);
    --input: oklch(0.9219 0 0);
    --ring: oklch(0.7090 0 0);
    --chart-1: oklch(0.762 0.121 268.8807);
    --chart-2: oklch(0.5429 0.2366 268.4747);
    --chart-3: oklch(0.4787 0.2656 267.596);
    --chart-4: oklch(0.4303 0.2586 266.8914);
    --chart-5: oklch(0.3727 0.2109 269.7479);
    --sidebar: oklch(0.9851 0 0);
    --sidebar-foreground: oklch(0.2138 0.0019 286.2347);
    --sidebar-primary: oklch(0.2138 0.0019 286.2347);
    --sidebar-primary-foreground: oklch(0.9851 0 0);
    --sidebar-accent: oklch(0.9702 0 0);
    --sidebar-accent-foreground: oklch(0.2138 0.0019 286.2347);
    --sidebar-border: oklch(0.9219 0 0);
    --sidebar-ring: oklch(0.7090 0 0);
    --font-sans: Nunito, ui-sans-serif, sans-serif, system-ui;
    --font-serif: ui-serif, Georgia, Cambria, "Times New Roman", Times, serif;
    --font-mono:
        ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono",
        "Courier New", monospace;
    --radius: 0.5rem;
    --shadow-x: -50px;
    --shadow-y: -50px;
    --shadow-blur: 0px;
    --shadow-spread: -50px;
    --shadow-opacity: 0;
    --shadow-color: oklch(0 0 0);
    --shadow-2xs: -50px -50px 0px -50px hsl(0 0% 0% / 0);
    --shadow-xs: -50px -50px 0px -50px hsl(0 0% 0% / 0);
    --shadow-sm:
        -50px -50px 0px -50px hsl(0 0% 0% / 0), -50px 1px 2px -51px hsl(0 0% 0% / 0);
    --shadow:
        -50px -50px 0px -50px hsl(0 0% 0% / 0), -50px 1px 2px -51px hsl(0 0% 0% / 0);
    --shadow-md:
        -50px -50px 0px -50px hsl(0 0% 0% / 0), -50px 2px 4px -51px hsl(0 0% 0% / 0);
    --shadow-lg:
        -50px -50px 0px -50px hsl(0 0% 0% / 0), -50px 4px 6px -51px hsl(0 0% 0% / 0);
    --shadow-xl:
        -50px -50px 0px -50px hsl(0 0% 0% / 0),
        -50px 8px 10px -51px hsl(0 0% 0% / 0);
    --shadow-2xl: -50px -50px 0px -50px hsl(0 0% 0% / 0);
    --tracking-normal: 0em;
    --spacing: 0.25rem;

    --color-background: var(--background);
    --color-foreground: var(--foreground);
    --color-card: var(--card);
    --color-card-foreground: var(--card-foreground);
    --color-popover: var(--popover);
    --color-popover-foreground: var(--popover-foreground);
    --color-primary: var(--primary);
    --color-primary-foreground: var(--primary-foreground);
    --color-secondary: var(--secondary);
    --color-secondary-foreground: var(--secondary-foreground);
    --color-muted: var(--muted);
    --color-muted-foreground: var(--muted-foreground);
    --color-accent: var(--accent);
    --color-accent-foreground: var(--accent-foreground);
    --color-destructive: var(--destructive);
    --color-destructive-foreground: var(--destructive-foreground);
    --color-border: var(--border);
    --color-input: var(--input);
    --color-ring: var(--ring);
    --color-chart-1: var(--chart-1);
    --color-chart-2: var(--chart-2);
    --color-chart-3: var(--chart-3);
    --color-chart-4: var(--chart-4);
    --color-chart-5: var(--chart-5);
    --color-sidebar: var(--sidebar);
    --color-sidebar-foreground: var(--sidebar-foreground);
    --color-sidebar-primary: var(--sidebar-primary);
    --color-sidebar-primary-foreground: var(--sidebar-primary-foreground);
    --color-sidebar-accent: var(--sidebar-accent);
    --color-sidebar-accent-foreground: var(--sidebar-accent-foreground);
    --color-sidebar-border: var(--sidebar-border);
    --color-sidebar-ring: var(--sidebar-ring);
    --radius-sm: calc(var(--radius) - 4px);
    --radius-md: calc(var(--radius) - 2px);
    --radius-lg: var(--radius);
    --radius-xl: calc(var(--radius) + 4px);

    /* !important beats the dark brand colors ui.colors() writes inline on <body>. */
    --q-primary: var(--primary) !important;
    --q-secondary: var(--secondary) !important;
    --q-accent: var(--accent) !important;
    --q-dark: var(--foreground);
    --q-dark-page: var(--background);
    --q-positive: rgb(52, 125, 57) !important;
    --q-negative: var(--destructive) !important;
    --q-info: var(--chart-2) !important;
    --q-warning: rgb(150, 102, 0) !important;
}

html, body, #q-app, .nicegui-content, .q-layout, .q-page-container, .q-page {
    background: var(--background);
    color: var(--foreground);
}

a {
    color: var(--foreground);
    text-decoration-thickness: 1px;
    text-underline-offset: 0.18em;
}
body {
    font-family: 'Nunito', ui-sans-serif, sans-serif, system-ui;
}

.q-page {
    width: 100%;
    max-width: 1840px;
    margin: 0 auto;
    padding: 1.5rem 1rem 3rem;
}
.q-tab-panels, .q-tab-panel {
    background: transparent !important;
    color: inherit;
}

.q-card, .q-btn, .q-field__control, .q-table, .q-chip, .q-banner, .q-menu, .q-dialog__inner > div {
    border-radius: var(--radius) !important;
}
.q-btn {
    min-height: 2.25rem;
    padding: 0.5rem 0.75rem;
    color: var(--foreground);
    font-weight: 600;
    text-transform: none !important;
}
.q-btn--outline {
    border-color: var(--border) !important;
}
.q-btn--flat {
    color: var(--foreground);
}
.q-field__control {
    min-height: 2.5rem;
}
.q-field__label,
.q-field__native,
.q-field__input,
.q-field__marginal {
    font-size: 0.875rem;
}
.q-dialog__inner > div {
    background: var(--popover);
    color: var(--popover-foreground);
    border: 1px solid var(--border);
}
.q-toggle {
    color: var(--foreground);
}
.q-toggle__label {
    color: var(--foreground);
    font-size: 0.875rem;
}
.q-checkbox,
.q-radio {
    color: var(--foreground);
}

.bg-primary {
    background: var(--primary) !important;
}
.text-primary, .q-field--focused, .q-checkbox, .q-radio, .q-toggle, .q-tab--active {
    color: var(--primary) !important;
}
.q-btn.bg-primary, .q-btn--standard.bg-primary {
    color: var(--primary-foreground) !important;
}
.q-btn.bg-primary.text-white, .q-btn--standard.bg-primary.text-white,
.q-btn.bg-primary .q-btn__content, .q-btn--standard.bg-primary .q-btn__content,
.q-btn.bg-primary .q-btn__content *, .q-btn--standard.bg-primary .q-btn__content * {
    color: var(--primary-foreground) !important;
}
.q-btn--outline {
    color: var(--foreground) !important;
}
.q-btn--outline:before {
    border-color: var(--border) !important;
}
.q-btn--flat:hover, .q-btn--outline:hover, .q-tab:hover {
    background: var(--accent) !important;
}
.tk-theme-toggle, .tk-theme-toggle .q-icon,
.tk-header-icon, .tk-header-icon .q-icon {
    background: transparent !important;
    color: inherit !important;
}
.tk-theme-toggle:hover, .tk-header-icon:hover {
    background: color-mix(in oklch, currentColor 14%, transparent) !important;
}
.q-btn.tk-period-button {
    background: transparent !important;
    color: var(--foreground) !important;
    border: 1px solid var(--border) !important;
}
.q-btn.tk-period-button .q-btn__content, .q-btn.tk-period-button .q-icon {
    color: var(--foreground) !important;
}
.q-btn.tk-period-button:hover {
    background: var(--accent) !important;
}
.q-btn.tk-period-button--active, .q-btn.tk-period-button--active:hover {
    background: var(--primary) !important;
    color: var(--primary-foreground) !important;
    border-color: var(--primary) !important;
}
.q-btn.tk-period-button--active .q-btn__content, .q-btn.tk-period-button--active .q-icon {
    color: var(--primary-foreground) !important;
}
.q-btn:focus-visible, .q-field--focused .q-field__control:before, .q-checkbox:focus-visible .q-checkbox__inner:before,
.q-radio:focus-visible .q-radio__inner:before, .q-toggle:focus-visible .q-toggle__inner:before {
    outline: 2px solid var(--ring);
    outline-offset: 2px;
}
.q-field__control, .q-field--outlined .q-field__control:before, .q-field--outlined .q-field__control:hover:before {
    border-color: var(--input) !important;
}
.q-field__control, .q-field__native, .q-field__input, .q-field__label, .q-field__marginal {
    color: var(--foreground) !important;
}
.q-field--focused .q-field__control:after {
    border-color: var(--primary) !important;
}
.q-field__bottom, .q-field__messages, .q-field__label, .q-field__native::placeholder {
    color: var(--muted-foreground) !important;
}
.q-checkbox__bg, .q-radio__inner--truthy .q-radio__bg, .q-toggle__thumb:after {
    color: var(--primary) !important;
}
.q-toggle__track {
    color: var(--muted-foreground) !important;
}
.q-toggle__inner--truthy .q-toggle__track {
    color: var(--primary) !important;
}
.q-tab--active .q-tab__indicator {
    background: var(--primary) !important;
}
.q-menu, .q-dialog__inner > div, .q-notification, .q-tooltip {
    background: var(--popover) !important;
    color: var(--popover-foreground) !important;
    border: 1px solid var(--border);
    box-shadow: none !important;
}
.tk-data-table {
    overflow: hidden;
    border: 1px solid var(--border);
    border-radius: var(--radius);
    background: var(--card);
    color: var(--card-foreground);
}
.tk-data-table .q-table__container,
.tk-data-table .q-table {
    background: transparent;
}
.tk-data-table .q-table thead tr,
.tk-data-table .q-table th,
.tk-data-table .q-table td,
.tk-data-table .q-table__card {
    border-color: var(--border) !important;
}
.tk-data-table .q-table th {
    height: 44px;
    padding: 0.625rem 1rem;
    color: var(--muted-foreground);
    background: var(--muted);
    font-size: 0.75rem;
    font-weight: 700;
}
.tk-data-table .q-table td {
    height: 52px;
    padding: 0.625rem 1rem;
}
.tk-data-table .q-table tbody tr {
    transition: background-color 120ms ease;
}
.tk-data-table .q-table tbody tr:hover {
    background: var(--accent);
}
.tk-data-table .q-table tbody tr:last-child td {
    border-bottom: 0;
}
.q-pagination .q-btn--active, .q-item.q-manual-focusable--focused, .q-item:hover {
    background: var(--accent) !important;
    color: var(--accent-foreground) !important;
}

.q-card {
    background: var(--card);
    color: var(--card-foreground);
    border: 1px solid var(--border);
    box-shadow: none;
}

.q-table {
    background: var(--card);
    color: var(--card-foreground);
}

.tk-header {
    background: var(--card);
    color: var(--card-foreground);
    border-bottom: 1px solid var(--border);
}
.tk-header a, .tk-header .q-btn, .tk-header .q-icon {
    color: inherit;
}
.tk-muted {
    color: var(--muted-foreground);
}
.tk-status {
    font-size: 0.875rem;
    font-weight: 600;
}
.tk-status--error {
    color: var(--negative, var(--destructive));
}
.tk-status--success {
    color: var(--q-positive);
}
.tk-surface {
    background: var(--muted);
}
.tk-border {
    border-color: var(--border);
}
.tk-profile-page {
    width: 100%;
    max-width: 1760px;
    margin: 0 auto;
}
.tk-profile-header, .tk-profile-panel {
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: var(--radius);
}
.tk-profile-hero {
    padding: 1.25rem;
}
.tk-profile-name {
    font-size: 1.7rem;
    font-weight: 700;
    line-height: 1.2;
}
.tk-profile-meta {
    color: var(--muted-foreground);
    font-size: 0.9rem;
}
.tk-intersection-spacer {
    height: 1px;
}
.tk-rank-badge {
    padding: 0.25rem 0.55rem;
    color: var(--q-info);
    background: color-mix(in srgb, var(--q-info) 18%, transparent);
    border: 1px solid color-mix(in srgb, var(--q-info) 48%, transparent);
    border-radius: 0.5rem;
}
.tk-profile-actions .q-btn {
    min-height: 2.5rem;
    border: 1px solid var(--border);
    background: var(--muted);
    color: var(--foreground);
    text-transform: none !important;
}
.tk-profile-page .q-btn {
    text-transform: none !important;
}
.tk-profile-actions .q-btn.tk-embed-button {
    background: var(--primary) !important;
    border-color: var(--primary) !important;
    color: var(--primary-foreground) !important;
}
.tk-profile-actions .q-btn.tk-embed-button .q-btn__content,
.tk-profile-actions .q-btn.tk-embed-button .q-icon {
    color: var(--primary-foreground) !important;
}
.tk-profile-summary {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    border-top: 1px solid var(--border);
}
.tk-profile-metric {
    min-width: 0;
    padding: 0.85rem 1.25rem;
    border-right: 1px solid var(--border);
}
.tk-profile-metric:last-child {
    border-right: 0;
}
.tk-profile-metric-label {
    color: var(--muted-foreground);
    font-size: 0.875rem;
}
.tk-profile-metric-value {
    margin-top: 0.2rem;
    font-size: 1.65rem;
    font-weight: 700;
    line-height: 1.2;
}
.tk-profile-controls {
    align-items: center;
    justify-content: space-between;
    gap: 0.75rem;
    margin: 1rem 0;
}
.tk-profile-tabs, .tk-period-tabs, .tk-segmented {
    border: 1px solid var(--border);
    border-radius: var(--radius);
    background: var(--muted);
}
.tk-profile-page .tk-heatmap-mode, .tk-profile-page .tk-chart-mode {
    gap: 0.15rem;
    padding: 0.2rem;
    border: 1px solid var(--border);
    border-radius: var(--radius);
    background: var(--muted);
}
.tk-profile-page .tk-heatmap-mode .q-btn, .tk-profile-page .tk-chart-mode .q-btn {
    min-height: 2rem;
    border-radius: 0.35rem !important;
    color: var(--muted-foreground);
    text-transform: none !important;
}
.tk-profile-page .tk-heatmap-mode .q-btn.bg-primary {
    background: var(--background) !important;
    color: var(--foreground) !important;
}
.tk-profile-page .tk-heatmap-mode .q-btn.bg-primary .q-btn__content {
    color: var(--foreground) !important;
}
.tk-profile-page .tk-chart-mode .q-btn.bg-primary {
    background: color-mix(in srgb, var(--q-info) 18%, transparent) !important;
    color: var(--q-info) !important;
}
.tk-profile-page .tk-chart-mode .q-btn.bg-primary .q-btn__content {
    color: var(--q-info) !important;
}
.tk-leaderboard-header {
    align-items: flex-end;
    justify-content: space-between;
    gap: 1rem;
}
.tk-leaderboard-controls {
    min-height: 2.5rem;
}
.tk-leaderboard-dates {
    margin-left: auto;
}
.tk-leaderboard-meta {
    color: var(--muted-foreground);
    font-size: 0.875rem;
}
.tk-leaderboard-summary {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    overflow: hidden;
    border: 1px solid var(--border);
    border-radius: var(--radius);
    background: var(--card);
}
.tk-leaderboard-metric {
    min-width: 0;
    padding: 0.85rem 1rem;
    border-right: 1px solid var(--border);
}
.tk-leaderboard-metric:last-child {
    border-right: 0;
}
.tk-control {
    border-radius: var(--radius);
}
.tk-button-primary,
.tk-profile-actions .q-btn.tk-embed-button {
    background: var(--primary) !important;
    border: 1px solid var(--primary) !important;
    color: var(--primary-foreground) !important;
}
.tk-button-primary .q-btn__content,
.tk-profile-actions .q-btn.tk-embed-button .q-btn__content,
.tk-profile-actions .q-btn.tk-embed-button .q-icon {
    color: var(--primary-foreground) !important;
}
.tk-button-secondary,
.tk-profile-actions .tk-button-secondary {
    background: var(--secondary) !important;
    border: 1px solid var(--border) !important;
    color: var(--foreground) !important;
}
.tk-button-danger {
    background: transparent !important;
    border: 1px solid var(--destructive) !important;
    color: var(--destructive) !important;
}
.tk-button-danger:hover {
    background: color-mix(in srgb, var(--destructive) 12%, transparent) !important;
}
.tk-profile-tabs .q-tab {
    min-height: 2.5rem;
    color: var(--muted-foreground);
    text-transform: none !important;
}
.tk-profile-tabs .q-tab__label {
    text-transform: none !important;
}
.tk-profile-tabs .q-tab--active {
    color: var(--q-info) !important;
    background: color-mix(in srgb, var(--q-info) 18%, transparent);
}
.tk-period-tabs {
    min-height: 2.5rem;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    padding: 0.25rem;
    gap: 0.125rem;
}
.q-btn.tk-period-button {
    min-height: 2rem;
    padding: 0 0.65rem;
    border: 0 !important;
    border-radius: 0.375rem !important;
    color: var(--muted-foreground) !important;
}
.q-btn.tk-period-button:hover {
    color: var(--foreground) !important;
    background: var(--accent) !important;
}
.q-btn.tk-period-button--active, .q-btn.tk-period-button--active:hover {
    background: color-mix(in srgb, var(--q-info) 18%, var(--muted)) !important;
    color: var(--q-info) !important;
}
.q-btn.tk-period-button--active .q-btn__content, .q-btn.tk-period-button--active .q-icon {
    color: var(--q-info) !important;
}
.tk-profile-grid {
    display: grid;
    width: 100%;
    grid-template-columns: minmax(0, 0.44fr) minmax(0, 0.56fr);
    align-items: start;
    gap: 0.85rem;
}
.tk-usage-stack {
    display: flex;
    min-width: 0;
    grid-column: 2;
    grid-row: 1 / span 2;
    flex-direction: column;
    gap: 0.85rem;
}
.tk-profile-panel {
    min-width: 0;
    padding: 1rem;
}
.tk-contribution-panel {
    grid-column: 1;
    grid-row: 1;
}
.tk-day-panel {
    grid-column: 1;
    grid-row: 2;
}
.tk-panel-title {
    font-size: 1.2rem;
    font-weight: 650;
}
.tk-panel-description {
    color: var(--muted-foreground);
    font-size: 0.9rem;
}
.tk-calendar-scroll {
    overflow-x: hidden;
}
.tk-calendar-month-row {
    display: grid;
    width: calc(100% - 2.1rem);
    grid-template-columns: repeat(var(--calendar-weeks, 53), minmax(0, 1fr));
    grid-auto-flow: column;
    gap: 2px;
    margin: 0 0 0.45rem 2.1rem;
}
.tk-calendar-month {
    min-width: 0;
    color: var(--muted-foreground);
    font-size: 0.75rem;
}
.tk-calendar-body {
    display: flex;
    width: 100%;
    align-items: start;
    gap: 0.55rem;
}
.tk-calendar-weekdays {
    display: grid;
    grid-template-rows: repeat(7, 8px);
    gap: 3px;
    width: 1.6rem;
    flex: none;
    padding-top: 0.05rem;
    color: var(--muted-foreground);
    font-size: 0.65rem;
}
.tk-heatmap-grid {
    display: grid;
    flex: 1 1 auto;
    min-width: 0;
    grid-template-columns: repeat(var(--calendar-weeks, 53), minmax(0, 1fr));
    grid-auto-flow: column;
    grid-template-rows: repeat(7, 8px);
    column-gap: 2px;
    row-gap: 2px;
    width: 100%;
    transform-origin: top left;
    transition: transform 180ms ease;
}
.tk-chart-card {
    border: 1px solid var(--border);
    background: var(--card);
    box-shadow: 0 10px 30px rgba(0, 0, 0, 0.12);
}
.tk-chart,
.tk-chart--small {
    width: 100%;
}
.tk-chart {
    height: 360px;
}
.tk-chart--small {
    height: 250px;
}
.tk-chart--local {
    width: 100%;
    height: 280px;
}
.q-btn.tk-calendar-cell {
    position: relative;
    width: 100% !important;
    min-width: 0 !important;
    height: 8px !important;
    min-height: 8px !important;
    padding: 0 !important;
    background: var(--tk-calendar-color, var(--muted));
    border: 1px solid rgb(255 255 255 / 5%);
    border-radius: 2px !important;
    box-shadow: none;
    transition: transform 100ms ease, filter 100ms ease;
}
.q-btn.tk-calendar-cell .q-btn__content {
    display: none;
}
.q-btn.tk-calendar-cell:hover,
.q-btn.tk-calendar-cell:focus-visible {
    z-index: 5;
    filter: brightness(1.3);
    transform: scale(1.25);
}
.q-btn.tk-calendar-cell--selected,
.q-btn.tk-calendar-cell--selected:hover,
.q-btn.tk-calendar-cell--selected:focus-visible {
    outline: 2px solid var(--foreground);
    outline-offset: 2px;
    z-index: 4;
}
.tk-heatmap-legend {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.5rem;
    color: var(--muted-foreground);
    font-size: 0.75rem;
}
.tk-heatmap-swatches {
    display: flex;
    gap: 0.25rem;
}
.tk-heatmap-swatch {
    width: 0.7rem;
    height: 0.7rem;
    border-radius: 3px;
}
.tk-chart-controls {
    display: grid;
    grid-template-columns: auto minmax(9rem, 0.8fr) minmax(8rem, 1fr) auto;
    align-items: center;
    gap: 0.6rem;
    padding: 0.75rem 0;
    border-top: 1px solid var(--border);
}
.tk-chart-controls .tk-chart-control {
    width: 100%;
}
.tk-chart-controls .tk-chart-control--display {
    max-width: 11rem;
}
.tk-chart-controls .tk-chart-control--provider {
    max-width: 14rem;
}
.tk-chart-controls .tk-chart-control--newest {
    justify-self: end;
    white-space: nowrap;
}
.tk-breakdown-metrics, .tk-fact-grid {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 0;
    margin-top: 0.85rem;
    overflow: hidden;
    border: 1px solid var(--border);
    border-radius: var(--radius);
}
.tk-fact-grid {
    grid-template-columns: repeat(4, minmax(0, 1fr));
}
.tk-breakdown-metric, .tk-fact {
    min-width: 0;
    padding: 0.7rem 0.8rem;
    border-right: 1px solid var(--border);
}
.tk-breakdown-metric:last-child, .tk-fact:last-child {
    border-right: 0;
}
.tk-breakdown-label, .tk-fact-label {
    color: var(--muted-foreground);
    font-size: 0.8rem;
}
.tk-breakdown-value, .tk-fact-value {
    overflow-wrap: anywhere;
    margin-top: 0.15rem;
    font-weight: 600;
}
.tk-token-mix-bar {
    display: flex;
    width: 100%;
    height: 0.8rem;
    overflow: hidden;
    gap: 2px;
    border-radius: 9999px;
    background: var(--muted);
}
.tk-token-mix-segment {
    position: relative;
    width: var(--tk-mix-size, 0%);
    min-width: 2px;
    height: 100%;
    border-radius: 9999px;
    background: var(--tk-swatch, var(--chart-1));
}
.tk-mix-0,
.tk-mix-0:before {
    background: var(--q-info);
}
.tk-mix-1,
.tk-mix-1:before {
    background: #34d399;
}
.tk-mix-2,
.tk-mix-2:before {
    background: #ec4899;
}
.tk-mix-3,
.tk-mix-3:before {
    background: #f59e0b;
}
.tk-mix-4,
.tk-mix-4:before {
    background: #d4d4d8;
}
.tk-token-mix-swatch.tk-mix-0 { background: var(--q-info) !important; }
.tk-token-mix-swatch.tk-mix-1 { background: #34d399 !important; }
.tk-token-mix-swatch.tk-mix-2 { background: #ec4899 !important; }
.tk-token-mix-swatch.tk-mix-3 { background: #f59e0b !important; }
.tk-token-mix-swatch.tk-mix-4 { background: #d4d4d8 !important; }
.tk-token-mix-swatch {
    background: var(--tk-swatch, var(--chart-1));
}
.tk-heatmap-swatch {
    background: var(--muted);
}
.tk-heatmap-level-0 { background: #151922; }
.tk-heatmap-level-1 { background: #18365b; }
.tk-heatmap-level-2 { background: #1c4f8a; }
.tk-heatmap-level-3 { background: #216bc0; }
.tk-heatmap-level-4 { background: #4b9bff; }
.tk-heatmap-grid--green .tk-calendar-level-0,
.tk-heatmap--green .tk-heatmap-level-0 { background: #151922; }
.tk-heatmap-grid--green .tk-calendar-level-1,
.tk-heatmap--green .tk-heatmap-level-1 { background: #183f32; }
.tk-heatmap-grid--green .tk-calendar-level-2,
.tk-heatmap--green .tk-heatmap-level-2 { background: #1b6545; }
.tk-heatmap-grid--green .tk-calendar-level-3,
.tk-heatmap--green .tk-heatmap-level-3 { background: #23895b; }
.tk-heatmap-grid--green .tk-calendar-level-4,
.tk-heatmap--green .tk-heatmap-level-4 { background: #42c783; }
.tk-heatmap-grid--orange .tk-calendar-level-0,
.tk-heatmap--orange .tk-heatmap-level-0 { background: #151922; }
.tk-heatmap-grid--orange .tk-calendar-level-1,
.tk-heatmap--orange .tk-heatmap-level-1 { background: #5c3218; }
.tk-heatmap-grid--orange .tk-calendar-level-2,
.tk-heatmap--orange .tk-heatmap-level-2 { background: #94501d; }
.tk-heatmap-grid--orange .tk-calendar-level-3,
.tk-heatmap--orange .tk-heatmap-level-3 { background: #c86f21; }
.tk-heatmap-grid--orange .tk-calendar-level-4,
.tk-heatmap--orange .tk-heatmap-level-4 { background: #f59e0b; }
.tk-heatmap-grid--blue .tk-calendar-level-0,
.tk-heatmap--blue .tk-calendar-level-0 { background: #151922 !important; }
.tk-heatmap-grid--blue .tk-calendar-level-1,
.tk-heatmap--blue .tk-calendar-level-1 { background: #18365b !important; }
.tk-heatmap-grid--blue .tk-calendar-level-2,
.tk-heatmap--blue .tk-calendar-level-2 { background: #1c4f8a !important; }
.tk-heatmap-grid--blue .tk-calendar-level-3,
.tk-heatmap--blue .tk-calendar-level-3 { background: #216bc0 !important; }
.tk-heatmap-grid--blue .tk-calendar-level-4,
.tk-heatmap--blue .tk-calendar-level-4 { background: #4b9bff !important; }
.tk-token-mix-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(min(100%, 7.5rem), 1fr));
    gap: 0.75rem;
}
.tk-token-mix-item {
    display: flex;
    min-width: 0;
    align-items: flex-start;
    gap: 0.5rem;
}
.tk-token-mix-copy {
    min-width: 0;
}
.tk-token-mix-label {
    color: var(--muted-foreground);
    font-size: 0.75rem;
    line-height: 1.25rem;
}
.tk-token-mix-values {
    min-width: 0;
    line-height: 1.25rem;
}
.tk-token-mix-amount {
    color: var(--foreground);
    font-size: 0.875rem;
    font-weight: 700;
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
}
.tk-token-mix-percentage {
    color: var(--muted-foreground);
    font-size: 0.75rem;
    font-weight: 500;
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
}
.tk-token-mix-swatch {
    width: 0.65rem;
    height: 0.65rem;
    flex: none;
    margin-top: 0.3rem;
    border-radius: 2px;
}
@media (max-width: 640px) {
    .tk-data-table .q-table th,
    .tk-data-table .q-table td {
        padding-right: 0.75rem;
        padding-left: 0.75rem;
    }
}
@media (max-width: 1080px) {
    .tk-profile-grid {
        grid-template-columns: minmax(0, 1fr);
    }
    .tk-contribution-panel, .tk-day-panel, .tk-usage-stack {
        grid-column: 1;
        grid-row: auto;
    }
}
@media (max-width: 720px) {
    .tk-chart-controls {
        grid-template-columns: repeat(2, minmax(0, 1fr));
    }
    .tk-chart-controls .tk-chart-mode,
    .tk-chart-controls .tk-chart-control--display,
    .tk-chart-controls .tk-chart-control--provider,
    .tk-chart-controls .tk-chart-control--newest {
        max-width: none;
        width: 100%;
        justify-self: stretch;
    }
    .tk-leaderboard-header {
        align-items: stretch;
        flex-direction: column;
    }
    .tk-leaderboard-dates {
        margin-left: 0;
    }
    .tk-leaderboard-dates .tk-control {
        flex: 1;
    }
    .tk-leaderboard-controls,
    .tk-profile-controls {
        align-items: stretch;
        flex-direction: column;
    }
    .tk-leaderboard-controls > .q-row,
    .tk-profile-controls > .q-row {
        width: 100%;
    }
    .tk-leaderboard-summary {
        grid-template-columns: repeat(2, minmax(0, 1fr));
    }
    .tk-leaderboard-metric:nth-child(2) {
        border-right: 0;
    }
    .tk-leaderboard-metric:nth-child(-n + 2) {
        border-bottom: 1px solid var(--border);
    }
    .tk-profile-controls {
        align-items: stretch;
        flex-direction: column;
    }
    .tk-period-tabs {
        justify-content: space-between;
    }
}
@media (max-width: 600px) {
    .tk-chart-controls {
        grid-template-columns: minmax(0, 1fr);
    }
    .tk-period-tabs {
        width: 100%;
    }
    .tk-period-tabs .tk-period-button {
        flex: 1;
        min-width: 0;
        padding: 0 0.35rem;
    }
    .tk-leaderboard-summary {
        grid-template-columns: repeat(2, minmax(0, 1fr));
    }
    .tk-leaderboard-metric:nth-child(2) {
        border-right: 0;
    }
    .tk-leaderboard-metric:nth-child(-n + 2) {
        border-bottom: 1px solid var(--border);
    }
    .tk-leaderboard-controls {
        align-items: stretch;
        flex-direction: column;
    }
    .tk-profile-hero {
        padding: 0.9rem;
    }
    .tk-profile-summary {
        grid-template-columns: repeat(2, minmax(0, 1fr));
    }
    .tk-profile-metric:nth-child(2) {
        border-right: 0;
    }
    .tk-profile-metric:nth-child(-n + 2) {
        border-bottom: 1px solid var(--border);
    }
    .tk-profile-metric-value {
        font-size: 1.35rem;
    }
    .tk-profile-actions {
        width: 100%;
        flex-wrap: wrap;
    }
    .tk-profile-actions .q-btn, .tk-profile-actions .q-link {
        flex: 1;
    }
    .tk-fact-grid {
        grid-template-columns: repeat(2, minmax(0, 1fr));
    }
    .tk-fact:nth-child(2) {
        border-right: 0;
    }
    .tk-fact:nth-child(-n + 2) {
        border-bottom: 1px solid var(--border);
    }
    .tk-token-mix-grid {
        grid-template-columns: repeat(2, minmax(0, 1fr));
    }
    .tk-chart-controls .q-toggle {
        margin-left: 0;
    }
}
</style>
"""


def inject_theme() -> None:
    ui.add_head_html(THEME_CSS, shared=True)
