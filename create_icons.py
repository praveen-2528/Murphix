from PIL import Image, ImageDraw
import os
from math import cos, sin, radians

def create_icon(name, color, size=(24, 24)):
    # Create a new image with a transparent background
    image = Image.new('RGBA', size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    
    # Draw a simple shape based on the icon name
    if name == 'keyboard':
        # Draw a keyboard shape
        draw.rectangle([2, 2, size[0]-2, size[1]-2], outline=color, width=2)
        draw.rectangle([4, 4, size[0]-4, size[1]-4], outline=color, width=1)
    elif name == 'mic':
        # Draw a microphone shape
        draw.ellipse([4, 4, size[0]-4, size[1]-4], outline=color, width=2)
        draw.rectangle([size[0]//2-2, size[1]-6, size[0]//2+2, size[1]-2], fill=color)
    elif name == 'mic_large':
        # Draw a larger microphone
        draw.ellipse([4, 4, size[0]-4, size[1]-4], outline=color, width=3)
        draw.rectangle([size[0]//2-3, size[1]-8, size[0]//2+3, size[1]-2], fill=color)
    elif name == 'search':
        # Draw a magnifying glass
        draw.ellipse([2, 2, size[0]-6, size[1]-6], outline=color, width=2)
        draw.line([size[0]-8, size[1]-8, size[0]-2, size[1]-2], fill=color, width=2)
    elif name == 'note':
        # Draw a note icon
        draw.rectangle([2, 2, size[0]-2, size[1]-2], outline=color, width=2)
        draw.line([6, 6, size[0]-6, 6], fill=color, width=2)
        draw.line([6, 12, size[0]-6, 12], fill=color, width=2)
        draw.line([6, 18, size[0]-6, 18], fill=color, width=2)
    elif name == 'settings':
        # Draw a gear icon
        center = size[0] // 2
        draw.ellipse([center-4, center-4, center+4, center+4], fill=color)
        for i in range(8):
            angle = radians(i * 45)
            x1 = center + int(8 * cos(angle))
            y1 = center + int(8 * sin(angle))
            x2 = center + int(12 * cos(angle))
            y2 = center + int(12 * sin(angle))
            draw.line([x1, y1, x2, y2], fill=color, width=2)
    elif name == 'media':
        # Draw a play button
        draw.polygon([(4, 4), (4, size[1]-4), (size[0]-4, size[1]//2)], fill=color)
    elif name == 'help':
        # Draw a question mark
        draw.ellipse([2, 2, size[0]-2, size[1]-2], outline=color, width=2)
        draw.text((size[0]//2-4, size[1]//2-8), "?", fill=color)
    
    # Save the image
    image.save(f'icons/{name}.png')

# Create icons directory if it doesn't exist
os.makedirs('icons', exist_ok=True)

# Generate icons
icons = ['keyboard', 'mic', 'mic_large', 'search', 'note', 'settings', 'media', 'help']
for icon in icons:
    create_icon(icon, (255, 255, 255))  # White color for icons 