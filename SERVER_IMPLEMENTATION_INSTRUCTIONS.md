# Instructions for FrameSync Server AI

## Task: Implement Push Notification System for Remote Clients

### Context

The FrameSync server currently has a "Display on Frame" button that calls `/api/display/{filename}`. This endpoint runs `display_image.py` locally on the server, which works for displays directly connected to the server. However, remote clients (like e-paper displays on separate Raspberry Pis) only poll for new images every hour, so they don't get immediate updates when the button is clicked.

**Goal**: Add a notification queue system so remote clients can be notified immediately when "Display on Frame" is clicked, allowing them to fetch and display images within seconds instead of waiting up to an hour.

---

## Implementation Steps

### Step 1: Add Notifications Table to Database

Add a new table to store pending notifications for devices.

**File to modify**: `database.py` or `server.py` (wherever database schema is defined)

**SQL to add**:
```sql
CREATE TABLE IF NOT EXISTS notifications (
    id TEXT PRIMARY KEY,
    device_id TEXT NOT NULL,
    action TEXT DEFAULT 'display_image',
    image_filename TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (device_id) REFERENCES devices(device_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_notifications_device ON notifications(device_id);
CREATE INDEX IF NOT EXISTS idx_notifications_created ON notifications(created_at);
```

**Run a database migration** to add this table to existing installations.

---

### Step 2: Add Database Helper Functions

**File to modify**: `database.py`

**Add these functions**:

```python
import uuid
from datetime import datetime

def create_notification(device_id, action='display_image', image_filename=None):
    """Create a notification for a device"""
    conn = get_db_connection()
    notification_id = str(uuid.uuid4())

    conn.execute('''
        INSERT INTO notifications (id, device_id, action, image_filename, created_at)
        VALUES (?, ?, ?, ?, ?)
    ''', (notification_id, device_id, action, image_filename, datetime.utcnow()))

    conn.commit()
    conn.close()
    return notification_id


def get_device_notifications(device_id):
    """Get pending notifications for a device"""
    conn = get_db_connection()
    notifications = conn.execute('''
        SELECT id, device_id, action, image_filename, created_at
        FROM notifications
        WHERE device_id = ?
        ORDER BY created_at ASC
    ''', (device_id,)).fetchall()
    conn.close()

    return [dict(row) for row in notifications]


def delete_notification(notification_id):
    """Delete a notification after it's been processed"""
    conn = get_db_connection()
    conn.execute('DELETE FROM notifications WHERE id = ?', (notification_id,))
    conn.commit()
    conn.close()


def cleanup_old_notifications(hours=24):
    """Clean up notifications older than specified hours"""
    conn = get_db_connection()
    conn.execute('''
        DELETE FROM notifications
        WHERE created_at < datetime('now', '-' || ? || ' hours')
    ''', (hours,))
    conn.commit()
    conn.close()
```

---

### Step 3: Add API Endpoint to Check Notifications

**File to modify**: `server.py`

**Add this endpoint**:

```python
@app.route('/api/devices/<device_id>/notifications', methods=['GET'])
@limiter.limit("120 per minute")  # Allow frequent polling
def get_notifications(device_id):
    """Get pending notifications for a device"""
    try:
        # Verify device exists
        device = get_device(device_id)
        if not device:
            return jsonify({'error': 'Device not found'}), 404

        # Get notifications
        notifications = get_device_notifications(device_id)

        if notifications:
            # Return the oldest notification
            notification = notifications[0]
            return jsonify({
                'has_update': True,
                'notification_id': notification['id'],
                'action': notification['action'],
                'image_filename': notification['image_filename'],
                'timestamp': notification['created_at']
            })
        else:
            return jsonify({'has_update': False})

    except Exception as e:
        logger.error(f"Error getting notifications: {e}")
        return jsonify({'error': str(e)}), 500
```

---

### Step 4: Add API Endpoint to Clear Notifications

**File to modify**: `server.py`

**Add this endpoint**:

```python
@app.route('/api/devices/<device_id>/notifications/<notification_id>', methods=['DELETE'])
@limiter.limit("120 per minute")
def clear_notification(device_id, notification_id):
    """Clear a notification after it's been processed by the client"""
    try:
        # Verify device exists and owns this notification
        notifications = get_device_notifications(device_id)
        if not any(n['id'] == notification_id for n in notifications):
            return jsonify({'error': 'Notification not found'}), 404

        # Delete the notification
        delete_notification(notification_id)

        return jsonify({'success': True})

    except Exception as e:
        logger.error(f"Error clearing notification: {e}")
        return jsonify({'error': str(e)}), 500
```

---

### Step 5: Modify Display Image Endpoint to Create Notifications

**File to modify**: `server.py`

**Update the existing `/api/display/{filename}` endpoint**:

```python
@app.route('/api/display/<filename>', methods=['POST'])
@limiter.limit("60 per minute")
def display_image(filename):
    """API endpoint to display an image on e-paper displays"""
    filename = secure_filename(filename)
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)

    if not os.path.exists(filepath):
        return jsonify({'error': 'File not found'}), 404

    try:
        # Call the local display script if available (for directly-connected display)
        display_script = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'display_image.py')
        local_display_success = False

        if os.path.exists(display_script):
            result = subprocess.run(
                ['python3', display_script, filepath],
                capture_output=True,
                text=True,
                timeout=30
            )
            local_display_success = (result.returncode == 0)

        # IMPORTANT: Also notify all remote devices that have permission to view this image
        # Get all devices that have access to this image
        devices_with_access = get_devices_for_image(filename)  # You may need to implement this

        notifications_created = 0
        for device in devices_with_access:
            create_notification(device['device_id'], 'display_image', filename)
            notifications_created += 1

        # Update current image tracking
        set_current_image(filename)

        # Return success
        response_message = f'Image displayed on e-paper'
        if notifications_created > 0:
            response_message += f' and {notifications_created} remote device(s) notified'

        return jsonify({
            'success': True,
            'message': response_message,
            'local_display': local_display_success,
            'notifications_sent': notifications_created
        })

    except subprocess.TimeoutExpired:
        return jsonify({'error': 'Display operation timed out'}), 500
    except Exception as e:
        logger.error(f"Error displaying image: {e}")
        return jsonify({'error': str(e)}), 500


def get_devices_for_image(filename):
    """Get all devices that have permission to view this image"""
    # This function should return all devices that have access to this image
    # Implementation depends on your existing permission system
    # Example:
    conn = get_db_connection()
    devices = conn.execute('''
        SELECT DISTINCT d.*
        FROM devices d
        INNER JOIN image_permissions ip ON d.device_id = ip.device_id
        WHERE ip.filename = ?
    ''', (filename,)).fetchall()
    conn.close()
    return [dict(row) for row in devices]
```

**Note**: You'll need to verify the exact table structure for image permissions in your database and adjust the `get_devices_for_image()` function accordingly.

---

### Step 6: Add Notification Cleanup Task

**File to modify**: `server.py`

**Add a periodic cleanup task** (can be called on server start or via a scheduled task):

```python
def cleanup_notifications_periodically():
    """Clean up old notifications (can be called from a cron job or timer)"""
    try:
        cleanup_old_notifications(hours=24)
        logger.info("Cleaned up old notifications")
    except Exception as e:
        logger.error(f"Error cleaning up notifications: {e}")

# Optionally, call this on server startup
cleanup_notifications_periodically()
```

---

### Step 7: Test the Implementation

**Testing checklist**:

1. **Test notification creation**:
   - Upload an image and assign it to a device
   - Click "Display on Frame"
   - Verify notification appears in database: `SELECT * FROM notifications`

2. **Test GET notifications endpoint**:
   - `curl http://localhost:5000/api/devices/epaper-display-001/notifications`
   - Should return `{"has_update": true, ...}` if notification exists

3. **Test DELETE notifications endpoint**:
   - `curl -X DELETE http://localhost:5000/api/devices/epaper-display-001/notifications/{notification_id}`
   - Verify notification is removed from database

4. **Test with real client**:
   - Start the updated client
   - Click "Display on Frame" on server
   - Verify client displays image within 10 seconds

---

## Important Notes

1. **Database Migration**: Make sure to run the migration to add the `notifications` table to existing installations

2. **Permission System**: The `get_devices_for_image()` function needs to be implemented based on your existing permission/access control system. Check your database schema for how image-to-device permissions are stored.

3. **Rate Limiting**: The notification endpoint has a higher rate limit (120/min) to allow frequent polling

4. **Backward Compatibility**: Existing clients will continue to work with regular polling; this system is additive

5. **Cleanup**: Consider adding a cron job or systemd timer to periodically run `cleanup_notifications_periodically()` to prevent the notifications table from growing indefinitely

---

## Questions to Answer

Before implementing, please verify:

1. What is your current database schema for storing which devices can access which images?
2. Do you have a `devices` table with `device_id` as the primary key?
3. Is there an `image_permissions` or similar table that links images to devices?
4. Do you want to clean up notifications automatically, and if so, how often?

---

## Expected Outcome

After implementation:
- When you click "Display on Frame" on the web interface, notifications are created for all devices with access to that image
- Remote clients check for notifications every 10 seconds
- Images appear on remote displays within 5-15 seconds of clicking the button
- Old notifications are automatically cleaned up
