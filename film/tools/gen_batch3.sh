#!/bin/bash
# Batch 3: empty chair (for shots before she sits) + blink for the wake-up pose.
cd "$(dirname "$0")/.."
python3 tools/nb.py assets/nb/chair_empty.jpg "Edit this illustration: remove the girl completely, leaving ONLY the empty white wooden chair, exactly as drawn, at the exact same position, size and angle, with the same line art and shading. Plain pure white background, nothing else." --in assets/nb/sit_tea.jpg --aspect 2:3 &
python3 tools/nb.py assets/nb/sit_wake_blink.jpg "Edit this illustration: the girl gently closes both eyes in a natural blink (eyelids fully closed, soft curved lash line), keeping the same soft smile. Change NOTHING else: keep the exact same pose, chair, book, framing, canvas, position, outfit, hair, colors, line art style and plain white background." --in assets/nb/sit_wake.jpg --aspect 2:3 &
wait
