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

html, body, #q-app, .nicegui-content, .q-layout, .q-page-container, .q-page {
    background: var(--background);
    color: var(--foreground);
}

body {
    font-family: 'Nunito', ui-sans-serif, sans-serif, system-ui;
}

.q-page {
    width: 100%;
    max-width: 1280px;
    margin: 0 auto;
    padding: 1.5rem 1rem 3rem;
}

.q-card, .q-btn, .q-field__control, .q-table, .q-chip, .q-banner, .q-menu, .q-dialog__inner > div {
    border-radius: var(--radius) !important;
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
.tk-theme-toggle, .tk-theme-toggle .q-icon {
    background: transparent !important;
    color: inherit !important;
}
.tk-theme-toggle:hover {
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
.q-table thead tr, .q-table th, .q-table td, .q-table__card {
    border-color: var(--border) !important;
}
.q-table th {
    color: var(--muted-foreground);
    font-weight: 600;
}
.q-table tbody tr:hover {
    background: var(--accent);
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
.tk-surface {
    background: var(--muted);
}
.tk-border {
    border-color: var(--border);
}
</style>
"""


def inject_theme() -> None:
    ui.add_head_html(THEME_CSS, shared=True)
