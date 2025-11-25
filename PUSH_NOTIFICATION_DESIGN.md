# FrameSync Push Notification System Design

## Architecture Overview

This design adds an immediate update mechanism to the FrameSync system using a notification queue approach. When you click "Display on Frame" on the server, it signals the client to immediately fetch and display the image instead of waiting for the polling interval.

## Design Choice: Notification Queue (Recommended)

**Why this approach:**
- Simple to implement (minimal code changes)
- No networking complexity (no port forwarding, firewalls, etc.)
- Works with existing client-server architecture
- Reliable (doesn't require persistent connections)
- Efficient (client only polls the notification endpoint frequently)

**How it works:**
1. Server maintains a notification queue/flag for each device
2. When "Display on Frame" is clicked, server adds device to notification queue
3. Client polls notification endpoint every 5-10 seconds (lightweight check)
4. When notification exists, client immediately fetches and displays the image
5. Client clears the notification after successful display

## API Changes Needed

### New Server Endpoint

**GET `/api/devices/{device_id}/notifications`**
- Returns pending notifications for a device
- Response format:
```json
{
  "has_update": true,
  "notification_id": "uuid-here",
  "action": "display_image",
  "image_filename": "example.jpg",  // optional, for specific image
  "timestamp": "2025-11-25T16:30:00Z"
}
```
or
```json
{
  "has_update": false
}
```

**DELETE `/api/devices/{device_id}/notifications/{notification_id}`**
- Clears a notification after client processes it
- Response: `{"success": true}`

### Modified Server Endpoint

**POST `/api/display/{filename}` (update existing)**
- When called, should also create notifications for all devices that have permission to view the image
- Continues to work for locally-connected displays
- Adds notification queue entries for remote clients

OR

**New: POST `/api/devices/{device_id}/notify`**
- Explicitly notify a specific device to update
- Payload: `{"image_filename": "example.jpg"}` (optional)
- Creates notification for that device

## Database Schema Addition

Add a `notifications` table to SQLite:

```sql
CREATE TABLE IF NOT EXISTS notifications (
    id TEXT PRIMARY KEY,
    device_id TEXT NOT NULL,
    action TEXT DEFAULT 'display_image',
    image_filename TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (device_id) REFERENCES devices(device_id)
);

CREATE INDEX idx_notifications_device ON notifications(device_id);
```

## Client Changes

### Two-tier Polling System
1. **Fast poll** (every 5-10 seconds): Check notification endpoint
2. **Slow poll** (every 1 hour): Regular image fetch (backup)

### Updated client.py Logic
```python
def check_notifications(config):
    """Check for pending notifications"""
    url = f"{config['server_url']}/api/devices/{config['device_id']}/notifications"
    response = requests.get(url, timeout=5)
    data = response.json()

    if data.get('has_update'):
        return data
    return None

def clear_notification(config, notification_id):
    """Clear a processed notification"""
    url = f"{config['server_url']}/api/devices/{config['device_id']}/notifications/{notification_id}"
    requests.delete(url, timeout=5)

def run_continuous_with_notifications(config):
    """Run with fast notification checking"""
    last_full_update = 0
    notification_check_interval = 10  # seconds

    while True:
        # Check for notifications (fast poll)
        notification = check_notifications(config)
        if notification:
            logger.info(f"Notification received: {notification}")
            run_once(config)
            clear_notification(config, notification['notification_id'])
            last_full_update = time.time()

        # Also do regular updates at the configured interval
        elif time.time() - last_full_update > config['update_interval']:
            run_once(config)
            last_full_update = time.time()

        time.sleep(notification_check_interval)
```

## Alternative Design: Direct Webhook (More Complex)

If you want true server-to-client push without any polling:

**Requirements:**
- Client must expose HTTP endpoint (e.g., port 8080)
- Network must allow server to reach client (port forwarding/VPN)
- Client needs webhook receiver endpoint

**Server Change:**
- Store webhook URL for each device during registration
- POST to webhook URL when "Display on Frame" clicked

**Client Change:**
- Run Flask server to receive webhooks
- Process webhook and trigger immediate display

**Not recommended because:**
- Networking complexity (NAT, firewalls)
- Security concerns (exposing client endpoints)
- More points of failure

## Implementation Priority

### Phase 1: Server Changes (Do This First)
1. Add `notifications` table to database
2. Add `/api/devices/{device_id}/notifications` GET endpoint
3. Add notification DELETE endpoint
4. Modify "Display on Frame" to create notifications

### Phase 2: Client Changes
1. Add notification checking function
2. Update continuous loop to check notifications frequently
3. Add notification clearing after successful display
4. Test end-to-end

## Testing Plan

1. **Test notification creation**: Click "Display on Frame", verify notification created in DB
2. **Test notification retrieval**: Client calls GET endpoint, receives notification
3. **Test immediate display**: Client displays image within 10 seconds of button click
4. **Test notification cleanup**: Verify notifications are deleted after processing
5. **Test fallback**: Verify regular polling still works if notification system fails

## Benefits

- **Immediate updates**: Images display within 5-10 seconds of clicking button
- **Low overhead**: Notification check is a small GET request
- **Reliable**: Falls back to regular polling if notifications fail
- **Simple**: No complex networking or persistent connections
- **Backward compatible**: Existing clients continue to work with polling

## Configuration

Add to client `.env`:
```bash
# Notification check interval in seconds (default: 10)
FRAMESYNC_NOTIFICATION_INTERVAL=10
```
