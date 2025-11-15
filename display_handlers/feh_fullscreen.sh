#!/bin/bash
# Display handler for X11 systems using feh image viewer
# Usage: feh_fullscreen.sh <image_path>

IMAGE_PATH="$1"

if [ -z "$IMAGE_PATH" ]; then
    echo "Error: No image path provided"
    exit 1
fi

if [ ! -f "$IMAGE_PATH" ]; then
    echo "Error: Image file not found: $IMAGE_PATH"
    exit 1
fi

# Kill any existing feh instances
pkill -f "feh.*--fullscreen" 2>/dev/null

# Display image in fullscreen mode
DISPLAY=:0 feh --fullscreen --hide-pointer --quiet "$IMAGE_PATH" &

echo "Image displayed in fullscreen with feh"
exit 0
