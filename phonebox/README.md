# PhoneBox on a dual-boot PC

## About

The phone shows pages supplied by the agent on the running operating system. Thanks to the PhoneBox authors for the Android app, USB and paired Wi-Fi connections, the page editor, widgets, telemetry, shortcuts and custom status updates. [Original PhoneBox project](https://github.com/ersinkoc/phonebox)

The Ubuntu setup uses Custom HTML for the clock, calendar, media card, control buttons and metrics. The process list is a built-in PhoneBox widget. When you tap a button, the widget sends a shortcut ID to the agent. The executable and its arguments live on the PC. In the other direction, a local service publishes state to the agent and the widget updates. This is how the microphone button picks up a mute change made in Ubuntu Sound settings.

## Install

Use one Android app and a desktop agent in each operating system. Pair each agent locally. Each has its own pages, shortcuts, handlers and start page. USB needs a data cable and USB debugging authorization on the phone. Pair Wi-Fi separately with each agent you want to use. The editor and the handlers in this kit run locally. [PhoneBox 0.9.32 connection guide](https://github.com/ersinkoc/phonebox/blob/v0.9.32/docs/SETUP.md)

- [Setup for Linux](linux/README.md#install)
- [Try just the microphone button](linux/examples/microphone/README.md#install)
- [Setup for Windows](windows/README.md)

Build page files from this repository to transfer the layout. Full agent settings and backups contain connection details. Keep those files and your machine-specific bindings on the PC where you use them.

## Check

Boot the OS you want to control and open the panel on the phone. Verify that its pages belong to that agent and that a tap changes the expected state on that PC. [Ubuntu checks](linux/README.md#check)

## Uninstall

Remove the pages, shortcuts and services from the agent where you installed them. [Ubuntu cleanup instructions](linux/README.md#uninstall)
