# Push Notifications - Quick Start Guide

## What Was Changed

The FrameSync system now supports **immediate push notifications** so that when you click "Display on Frame" on the server web interface, your e-paper display updates within 5-10 seconds instead of waiting up to an hour.

## How It Works

**Old system:**
- Client polls server every 3600 seconds (1 hour)
- Clicking "Display on Frame" doesn't notify clients
- Images could take up to an hour to appear

**New system:**
- Client checks for notifications every 10 seconds (configurable)
- Server creates notification when "Display on Frame" is clicked
- Client receives notification and immediately fetches/displays image
- Images appear within 5-15 seconds

## Implementation Status

### Client Side (THIS MACHINE) - ✅ COMPLETE

The client code has been updated with:
- New notification checking functions
- Fast polling loop (every 10 seconds by default)
- Automatic notification clearing after processing
- Backward compatible with old server

**Files modified:**
- `/home/r2/framesync-client/client.py` - Added notification support
- `/home/r2/framesync-client/.env.example` - Added `FRAMESYNC_NOTIFICATION_INTERVAL`

### Server Side - ⏳ NEEDS IMPLEMENTATION

The server needs to be updated by following the instructions in:
**`SERVER_IMPLEMENTATION_INSTRUCTIONS.md`**

Give that file to your server AI to implement the changes.

## Testing After Server Implementation

### 1. Update Client Configuration

If you want to use the updated client from `/home/r2/framesync-client`:

```bash
# Copy .env to the new client location
cp /home/r2/frame-sync/.env /home/r2/framesync-client/.env

# Add the notification interval (optional, defaults to 10)
echo "FRAMESYNC_NOTIFICATION_INTERVAL=10" >> /home/r2/framesync-client/.env

# Update service to use new client location
sudo nano /etc/systemd/system/framesync-client.service
# Change WorkingDirectory to: /home/r2/framesync-client

# Reload and restart
sudo systemctl daemon-reload
sudo systemctl restart framesync-client
```

### 2. Test the System

1. **Check client logs:**
   ```bash
   sudo journalctl -u framesync-client -f
   ```

2. **Upload an image to the server** and assign it to your device

3. **Click "Display on Frame"** in the web interface

4. **Watch the client logs** - you should see:
   ```
   INFO - Notification received: display_image
   INFO - Processing notification - triggering immediate update
   INFO - Fetching next image from server...
   INFO - Next image: your_image.jpg
   INFO - Downloading image...
   INFO - Image displayed successfully
   INFO - Cleared notification: <notification_id>
   ```

5. **Verify timing** - image should appear within 10-15 seconds

### 3. If Notifications Don't Work

The client will automatically fall back to regular polling, so:
- If server notifications aren't implemented yet, client still works (polls every hour)
- If notification endpoint returns 404, client logs it and continues normally
- No breaking changes - fully backward compatible

## Configuration Options

Edit `.env` to customize:

```bash
# How often to check for notifications (in seconds)
FRAMESYNC_NOTIFICATION_INTERVAL=10

# Regular update interval (fallback if notifications fail)
FRAMESYNC_UPDATE_INTERVAL=3600
```

**Recommended values:**
- `FRAMESYNC_NOTIFICATION_INTERVAL=10` - Good balance (default)
- `FRAMESYNC_NOTIFICATION_INTERVAL=5` - More responsive, slightly more network traffic
- `FRAMESYNC_NOTIFICATION_INTERVAL=30` - Less network traffic, slower response

## Troubleshooting

### Notifications not working
- Check server logs to verify notification endpoint is implemented
- Test endpoint manually: `curl http://your-server:5000/api/devices/epaper-display-001/notifications`
- Verify client is checking notifications: look for "Notification received" in logs

### Client not updating at all
- Check if service is running: `systemctl status framesync-client`
- Verify network connectivity to server
- Check `.env` configuration is correct

### Images delayed by more than 15 seconds
- Check `FRAMESYNC_NOTIFICATION_INTERVAL` - may be set too high
- Verify network latency to server
- Check server response time

## Architecture Diagram

```
┌─────────────────────────────────────────────────┐
│  Web Interface (User)                           │
└──────────────┬──────────────────────────────────┘
               │
               │ Click "Display on Frame"
               ▼
┌─────────────────────────────────────────────────┐
│  Server: POST /api/display/{filename}           │
│  1. Display locally (if connected)              │
│  2. Create notification in database             │
└──────────────┬──────────────────────────────────┘
               │
               │ Notification stored
               ▼
┌─────────────────────────────────────────────────┐
│  Database: notifications table                  │
│  - notification_id                              │
│  - device_id: epaper-display-001                │
│  - action: display_image                        │
│  - image_filename                               │
└──────────────┬──────────────────────────────────┘
               │
               │ Client polls every 10 seconds
               ▼
┌─────────────────────────────────────────────────┐
│  Client: GET /api/devices/{id}/notifications    │
│  1. Check for notifications                     │
│  2. If notification exists, fetch image         │
│  3. Display image                               │
│  4. DELETE notification after success           │
└─────────────────────────────────────────────────┘
```

## Next Steps

1. **Give server instructions to your server AI**: Share `SERVER_IMPLEMENTATION_INSTRUCTIONS.md`
2. **Wait for server implementation**: The server needs to add the notification endpoints
3. **Update client configuration**: Point systemd service to use updated client
4. **Test end-to-end**: Click "Display on Frame" and verify fast updates
5. **Adjust polling interval**: Fine-tune `FRAMESYNC_NOTIFICATION_INTERVAL` if needed

## Questions?

- See `PUSH_NOTIFICATION_DESIGN.md` for detailed architecture
- See `SERVER_IMPLEMENTATION_INSTRUCTIONS.md` for server-side details
- Check client logs: `sudo journalctl -u framesync-client -f`
