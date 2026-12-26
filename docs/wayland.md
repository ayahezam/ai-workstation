# Wayland notes

Host-level input tools (PyAutoGUI, xdotool) do not work on Wayland. GUI automation runs in a container with a virtual display (Xvfb + VNC), never the host desktop. Use `UWU_BROWSER_HEADLESS=true` (default) for CI-safe headless.
