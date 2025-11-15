#!/usr/bin/env python3
"""
Display handler using pygame for touchscreen devices
Requires: pygame
Install: pip3 install pygame
"""

import sys
import os
import pygame

def display_image(image_path):
    """Display image fullscreen using pygame"""

    if not os.path.exists(image_path):
        print(f"Error: Image file not found: {image_path}")
        return 1

    try:
        # Initialize pygame
        pygame.init()

        # Get display info
        display_info = pygame.display.Info()
        screen_width = display_info.current_w
        screen_height = display_info.current_h

        # Create fullscreen window
        screen = pygame.display.set_mode((screen_width, screen_height), pygame.FULLSCREEN)
        pygame.display.set_caption('FrameSync')
        pygame.mouse.set_visible(False)

        # Load and scale image
        image = pygame.image.load(image_path)
        image_rect = image.get_rect()

        # Calculate scaling to fit screen while maintaining aspect ratio
        width_ratio = screen_width / image_rect.width
        height_ratio = screen_height / image_rect.height
        scale = min(width_ratio, height_ratio)

        new_width = int(image_rect.width * scale)
        new_height = int(image_rect.height * scale)

        scaled_image = pygame.transform.smoothscale(image, (new_width, new_height))

        # Center image on black background
        screen.fill((0, 0, 0))
        x = (screen_width - new_width) // 2
        y = (screen_height - new_height) // 2
        screen.blit(scaled_image, (x, y))

        pygame.display.flip()

        print(f"Image displayed: {image_path}")

        # Keep display for a short time (systemd will handle persistence)
        pygame.time.wait(1000)

        pygame.quit()
        return 0

    except Exception as e:
        print(f"Error displaying image: {e}")
        pygame.quit()
        return 1

if __name__ == '__main__':
    if len(sys.argv) != 2:
        print("Usage: pygame_display.py <image_path>")
        sys.exit(1)

    sys.exit(display_image(sys.argv[1]))
