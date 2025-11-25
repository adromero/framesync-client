#!/usr/bin/env python3
"""
FrameSync Client - Universal Display Client

This client connects to a remote FrameSync server, fetches images,
and displays them on any connected display device using a configurable display handler.
"""

import os
import sys
import time
import requests
import logging
import subprocess
from pathlib import Path
from dotenv import load_dotenv

# Get script directory
SCRIPT_DIR = Path(__file__).parent.resolve()
ENV_FILE = SCRIPT_DIR / '.env'
CACHE_DIR = SCRIPT_DIR / 'image_cache'

# Logging setup
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def load_config():
    """Load configuration from .env file"""
    # Load .env file if it exists
    if ENV_FILE.exists():
        load_dotenv(ENV_FILE)
        logger.info(f"Loaded configuration from {ENV_FILE}")
    else:
        logger.warning(f"No .env file found at {ENV_FILE}")
        logger.info("Using environment variables or defaults")

    # Load configuration from environment variables with defaults
    config = {
        'server_url': os.getenv('FRAMESYNC_SERVER_URL', 'http://localhost:5000'),
        'device_id': os.getenv('FRAMESYNC_DEVICE_ID', 'display-001'),
        'device_name': os.getenv('FRAMESYNC_DEVICE_NAME', 'Display Device'),
        'device_type': os.getenv('FRAMESYNC_DEVICE_TYPE', 'display'),
        'update_interval': int(os.getenv('FRAMESYNC_UPDATE_INTERVAL', '3600')),
        'notification_interval': int(os.getenv('FRAMESYNC_NOTIFICATION_INTERVAL', '10')),
        'display_handler': os.getenv('FRAMESYNC_DISPLAY_HANDLER', 'python3 {script_dir}/display_image.py {image_path}'),
        'metadata': {
            'display_type': os.getenv('FRAMESYNC_DISPLAY_TYPE', 'generic'),
            'resolution': os.getenv('FRAMESYNC_RESOLUTION', 'auto')
        }
    }

    return config


def save_config(config):
    """Save configuration to .env file"""
    env_content = f"""# FrameSync Client Configuration
# Server configuration
FRAMESYNC_SERVER_URL={config['server_url']}

# Device identification
FRAMESYNC_DEVICE_ID={config['device_id']}
FRAMESYNC_DEVICE_NAME={config['device_name']}
FRAMESYNC_DEVICE_TYPE={config['device_type']}

# Update interval in seconds (default: 3600 = 1 hour)
FRAMESYNC_UPDATE_INTERVAL={config['update_interval']}

# Display handler command
# Placeholders: {{script_dir}} = client directory, {{image_path}} = downloaded image
FRAMESYNC_DISPLAY_HANDLER={config['display_handler']}

# Device metadata
FRAMESYNC_DISPLAY_TYPE={config['metadata'].get('display_type', 'generic')}
FRAMESYNC_RESOLUTION={config['metadata'].get('resolution', 'auto')}
"""

    with open(ENV_FILE, 'w') as f:
        f.write(env_content)

    logger.info(f"Configuration saved to {ENV_FILE}")


def register_device(config):
    """Register this device with the FrameSync server"""
    url = f"{config['server_url']}/api/devices/register"

    payload = {
        'device_id': config['device_id'],
        'name': config['device_name'],
        'device_type': config['device_type'],
        'metadata': config['metadata']
    }

    try:
        logger.info(f"Registering device with server at {config['server_url']}...")
        response = requests.post(url, json=payload, timeout=10)
        response.raise_for_status()

        data = response.json()
        if data.get('success'):
            if data.get('is_new'):
                logger.info(f"Device registered successfully: {config['device_id']}")
            else:
                logger.info(f"Device updated successfully: {config['device_id']}")
            return True
        else:
            logger.error(f"Registration failed: {data}")
            return False

    except requests.exceptions.RequestException as e:
        logger.error(f"Failed to register device: {e}")
        return False


def check_notifications(config):
    """Check for pending notifications from the server"""
    url = f"{config['server_url']}/api/devices/{config['device_id']}/notifications"

    try:
        response = requests.get(url, timeout=5)
        response.raise_for_status()

        data = response.json()
        if data.get('has_update'):
            logger.info(f"Notification received: {data.get('action', 'display_image')}")
            return data
        return None

    except requests.exceptions.RequestException as e:
        logger.debug(f"Failed to check notifications: {e}")
        return None


def clear_notification(config, notification_id):
    """Clear a notification after it has been processed"""
    url = f"{config['server_url']}/api/devices/{config['device_id']}/notifications/{notification_id}"

    try:
        response = requests.delete(url, timeout=5)
        response.raise_for_status()
        logger.info(f"Cleared notification: {notification_id}")
        return True

    except requests.exceptions.RequestException as e:
        logger.warning(f"Failed to clear notification: {e}")
        return False


def get_next_image(config):
    """Fetch the next image URL from the server"""
    url = f"{config['server_url']}/api/devices/{config['device_id']}/next"

    try:
        logger.info("Fetching next image from server...")
        response = requests.get(url, timeout=10)
        response.raise_for_status()

        data = response.json()
        if 'image' in data and 'url' in data:
            image_info = data['image']
            image_url = config['server_url'] + data['url']
            logger.info(f"Next image: {image_info['filename']}")
            return image_url, image_info['filename']
        else:
            logger.warning("No images available for this device")
            return None, None

    except requests.exceptions.RequestException as e:
        logger.error(f"Failed to fetch next image: {e}")
        return None, None


def download_image(url, filename):
    """Download image from server to cache"""
    CACHE_DIR.mkdir(exist_ok=True)
    filepath = CACHE_DIR / filename

    try:
        logger.info(f"Downloading image: {filename}...")
        response = requests.get(url, timeout=30, stream=True)
        response.raise_for_status()

        with open(filepath, 'wb') as f:
            for chunk in response.iter_content(chunk_size=8192):
                f.write(chunk)

        logger.info(f"Image downloaded to: {filepath}")
        return str(filepath)

    except requests.exceptions.RequestException as e:
        logger.error(f"Failed to download image: {e}")
        return None


def display_image(filepath, config):
    """Display image using the configured display handler"""
    try:
        # Get the display handler command
        handler = config.get('display_handler', 'python3 {script_dir}/display_image.py {image_path}')

        # Replace placeholders
        command = handler.format(
            script_dir=str(SCRIPT_DIR),
            image_path=filepath
        )

        logger.info(f"Displaying image: {filepath}")
        logger.info(f"Using handler: {command}")

        # Execute the display handler
        result = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            timeout=120  # 2 minute timeout
        )

        if result.returncode == 0:
            logger.info("Image displayed successfully")
            if result.stdout:
                logger.debug(f"Handler output: {result.stdout}")
            return True
        else:
            logger.error(f"Display handler failed with code {result.returncode}")
            if result.stderr:
                logger.error(f"Handler error: {result.stderr}")
            return False

    except subprocess.TimeoutExpired:
        logger.error("Display handler timed out")
        return False
    except Exception as e:
        logger.error(f"Error displaying image: {e}")
        return False


def display_specific_image(filename, config):
    """Download and display a specific image by filename"""
    # Construct the image URL
    image_url = f"{config['server_url']}/uploads/{filename}"

    logger.info(f"Displaying specific image from notification: {filename}")

    # Download the image
    filepath = download_image(image_url, filename)
    if not filepath:
        logger.error("Failed to download specific image")
        return False

    # Display the image
    if not display_image(filepath, config):
        logger.error("Failed to display specific image")
        return False

    # Cleanup old images
    cleanup_cache()

    return True


def cleanup_cache():
    """Clean up old cached images, keeping only the most recent 5"""
    if not CACHE_DIR.exists():
        return

    try:
        # Get all files in cache with their modification times
        files = []
        for filepath in CACHE_DIR.iterdir():
            if filepath.is_file():
                mtime = filepath.stat().st_mtime
                files.append((filepath, mtime))

        # Sort by modification time (newest first)
        files.sort(key=lambda x: x[1], reverse=True)

        # Keep only the 5 most recent files
        for filepath, _ in files[5:]:
            logger.info(f"Removing old cached image: {filepath}")
            filepath.unlink()

    except Exception as e:
        logger.error(f"Error cleaning up cache: {e}")


def run_once(config):
    """Fetch and display one image"""
    # Register device
    if not register_device(config):
        logger.warning("Failed to register device, but continuing anyway...")

    # Get next image
    image_url, filename = get_next_image(config)
    if not image_url:
        logger.error("No image to display")
        return False

    # Download image
    filepath = download_image(image_url, filename)
    if not filepath:
        logger.error("Failed to download image")
        return False

    # Display image
    if not display_image(filepath, config):
        logger.error("Failed to display image")
        return False

    # Cleanup old images
    cleanup_cache()

    return True


def run_continuous(config):
    """Run in continuous mode with notification support"""
    logger.info("Starting FrameSync client in continuous mode")
    logger.info(f"Server: {config['server_url']}")
    logger.info(f"Device ID: {config['device_id']}")
    logger.info(f"Update interval: {config['update_interval']} seconds")
    logger.info(f"Notification check interval: {config['notification_interval']} seconds")

    last_full_update = 0

    while True:
        try:
            # Check for notifications (fast poll)
            notification = check_notifications(config)

            if notification:
                logger.info("Processing notification - triggering immediate update")

                # If notification specifies a specific image, display that one
                if notification.get('image_filename'):
                    success = display_specific_image(notification['image_filename'], config)
                else:
                    # Otherwise, fetch next random image
                    success = run_once(config)

                # Clear the notification after processing (even if display failed)
                if 'notification_id' in notification:
                    clear_notification(config, notification['notification_id'])

                if success:
                    last_full_update = time.time()

            # Also do regular updates at the configured interval (fallback)
            elif time.time() - last_full_update >= config['update_interval']:
                logger.info("Regular scheduled update")
                run_once(config)
                last_full_update = time.time()

        except Exception as e:
            logger.error(f"Error in update cycle: {e}")

        # Wait for next notification check
        time.sleep(config['notification_interval'])


def main():
    """Main entry point"""
    # Load configuration
    config = load_config()

    # Parse command line arguments
    if len(sys.argv) > 1:
        if sys.argv[1] == '--once':
            # Run once and exit
            logger.info("Running in single-shot mode")
            success = run_once(config)
            sys.exit(0 if success else 1)
        elif sys.argv[1] == '--configure':
            # Interactive configuration
            print("\n=== FrameSync Client Configuration ===\n")
            config['server_url'] = input(f"Server URL [{config['server_url']}]: ").strip() or config['server_url']
            config['device_id'] = input(f"Device ID [{config['device_id']}]: ").strip() or config['device_id']
            config['device_name'] = input(f"Device Name [{config['device_name']}]: ").strip() or config['device_name']

            interval_input = input(f"Update interval in seconds [{config['update_interval']}]: ").strip()
            if interval_input:
                try:
                    config['update_interval'] = int(interval_input)
                except ValueError:
                    print("Invalid interval, keeping default")

            save_config(config)
            print(f"\nConfiguration saved to {CONFIG_FILE}")

            # Test connection
            print("\nTesting connection to server...")
            if register_device(config):
                print("✓ Successfully connected to server")
            else:
                print("✗ Failed to connect to server")

            sys.exit(0)
        else:
            print("Usage:")
            print("  client.py              - Run in continuous mode (daemon)")
            print("  client.py --once       - Fetch and display one image, then exit")
            print("  client.py --configure  - Interactive configuration setup")
            sys.exit(1)

    # Default: run in continuous mode
    try:
        run_continuous(config)
    except KeyboardInterrupt:
        logger.info("\nShutdown requested by user")
        sys.exit(0)


if __name__ == '__main__':
    main()
