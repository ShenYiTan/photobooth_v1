# Raspberry Pi DIY Photobooth (v1.0)

An embedded, retro-themed DIY photobooth kiosk built using a Raspberry Pi 4B and a 3D-printed enclosure. The system captures live multi-shot sessions, composites vertical photo strips with customizable vintage templates, and transfers print jobs via SSH to a Canon SELPHY CP1500 dye-sublimation printer.

---

## System Architecture

The setup consists of three core units:
1. **Photo Machine:** Standalone kiosk housing the Raspberry Pi 4B, 7-inch display, Camera Module 3, and internal cooling.
2. **Host Laptop:** Windows laptop establishing an SSH connection to run/monitor the session script and download finalized strips.
3. **Print Subsystem:** Canon SELPHY CP1500 wireless dye-sublimation printer producing laminated postcard photo strips.
## Software Pipeline & Setup

### Dependencies
```bash
sudo apt update
sudo apt install python3-pygame python3-opencv python3-pil libcamera-apps -y