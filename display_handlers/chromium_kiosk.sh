#!/bin/bash
# Display handler for tablets/smart displays using Chromium in kiosk mode
# Usage: chromium_kiosk.sh <image_path>

IMAGE_PATH="$1"

if [ -z "$IMAGE_PATH" ]; then
    echo "Error: No image path provided"
    exit 1
fi

if [ ! -f "$IMAGE_PATH" ]; then
    echo "Error: Image file not found: $IMAGE_PATH"
    exit 1
fi

# Create a simple HTML file to display the image
HTML_FILE="/tmp/framesync_display.html"
cat > "$HTML_FILE" << EOF
<!DOCTYPE html>
<html>
<head>
    <style>
        body {
            margin: 0;
            padding: 0;
            background: black;
            display: flex;
            align-items: center;
            justify-content: center;
            height: 100vh;
            overflow: hidden;
        }
        img {
            max-width: 100%;
            max-height: 100%;
            object-fit: contain;
        }
    </style>
</head>
<body>
    <img src="file://$IMAGE_PATH" alt="Frame">
</body>
</html>
EOF

# Kill existing chromium instances
pkill -f "chromium.*--kiosk" 2>/dev/null
sleep 1

# Launch chromium in kiosk mode
DISPLAY=:0 chromium-browser \
    --kiosk \
    --noerrdialogs \
    --disable-infobars \
    --no-first-run \
    --check-for-update-interval=31536000 \
    "file://$HTML_FILE" &

echo "Image displayed in Chromium kiosk mode"
exit 0
