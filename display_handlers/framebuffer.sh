#!/bin/bash
# Display handler for Linux framebuffer (no X11 required)
# Requires: fbi (framebuffer imageviewer)
# Usage: framebuffer.sh <image_path>

IMAGE_PATH="$1"

if [ -z "$IMAGE_PATH" ]; then
    echo "Error: No image path provided"
    exit 1
fi

if [ ! -f "$IMAGE_PATH" ]; then
    echo "Error: Image file not found: $IMAGE_PATH"
    exit 1
fi

# Check if fbi is installed
if ! command -v fbi &> /dev/null; then
    echo "Error: fbi is not installed. Install with: sudo apt install fbi"
    exit 1
fi

# Display image on framebuffer
# -a: auto zoom, -noverbose: quiet mode, -T 1: use /dev/tty1
fbi -a --noverbose -T 1 "$IMAGE_PATH" << EOF
q
EOF

echo "Image displayed on framebuffer"
exit 0
