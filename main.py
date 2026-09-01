import os
# 1. FORCE DISPLAY TO HDMI (Critical for Pi)
os.environ["DISPLAY"] = ":0"
os.environ["SDL_VIDEODRIVER"] = "x11"

import pygame
import cv2
import numpy as np
import time
import shutil
from datetime import datetime
from PIL import Image, ImageOps, ImageDraw, ImageFont

# 1. SETUP & DIMENSIONS
SCREEN_W, SCREEN_H = 1024, 600
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)

class PhotoboothApp:
    def __init__(self):
        pygame.init()
        # 2. NOFRAME hides the Pi taskbar for a true kiosk experience
        self.screen = pygame.display.set_mode((SCREEN_W, SCREEN_H), pygame.FULLSCREEN)
        pygame.display.set_caption("Windows Retro Photobooth")
        
        # 3. Pi Camera Setup with V4L2 and Fallback
        self.cap = cv2.VideoCapture(0, cv2.CAP_V4L2)
        if not self.cap.isOpened():
            print("Error: OpenCV could not find webcam on 0. Trying 4...")
            self.cap = cv2.VideoCapture(4, cv2.CAP_V4L2)
            if not self.cap.isOpened():
                print("Fatal Error: Could not open any camera!")
                exit()
            
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 800)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 533)
        
        # --- DIRECTORIES SETUP ---
        self.base_dir = os.path.dirname(os.path.abspath(__file__))
        self.capture_dir = os.path.join(self.base_dir, "captures")
        self.archive_dir = os.path.join(self.base_dir, "archieve")
        self.strip_dir = os.path.join(self.base_dir, "strip")
        
        for folder in [self.capture_dir, self.archive_dir, self.strip_dir]:
            if not os.path.exists(folder):
                os.makedirs(folder)

        # --- ASSETS ---
        self.load_assets()

        # --- STATE VARIABLES ---
        self.state = "PAGE1"  # PAGE1, PAGE2_IDLE, PAGE2_CAPTURE, PAGE2_DONE, PAGE3, PAGE4
        self.live_frame = None
        
        self.captured_thumbnails = []
        self.current_session_photos = [] # Store file paths of current 4 photos
        self.current_strip_filename = "" # Store the final generated strip path
        self.preview_strip_surface = None # Pygame surface for Page 4
        
        self.capture_count = 0
        self.countdown_val = 3
        self.last_timer_tick = 0

    def load_assets(self):
        """Safely load backgrounds and fonts"""
        def load_bg(name):
            try:
                bg = pygame.image.load(os.path.join(self.base_dir, name)).convert()
                return pygame.transform.scale(bg, (SCREEN_W, SCREEN_H))
            except:
                print(f"Warning: {name} not found.")
                surf = pygame.Surface((SCREEN_W, SCREEN_H))
                surf.fill((50, 50, 50))
                return surf

        self.bg1 = load_bg("bg1.png")
        self.bg2 = load_bg("bg2.png")
        self.bg3 = load_bg("bg3.png")
        self.bg4 = load_bg("bg4.png")

        # Load Fonts
        font_path = os.path.join(self.base_dir, "tahoma.ttf")
        try:
            self.font_btn = pygame.font.Font(font_path, 17)
        except:
            self.font_btn = pygame.font.SysFont("Tahoma", 17)
            
        self.font_countdown = pygame.font.SysFont("Arial", 120, bold=True)
        self.stamp_font_path = os.path.join(self.base_dir, "ARIAL.TTF")

    def get_cam_frame(self, target_w, target_h):
        ret, frame = self.cap.read()
        if ret:
            # 4. Mirror the camera feed for the live preview
            frame = cv2.flip(frame, 1)
            frame = cv2.resize(frame, (int(target_w), int(target_h)))
            frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            frame = np.swapaxes(frame, 0, 1)
            return pygame.surfarray.make_surface(frame)
        return None

    def run(self):
        running = True
        while running:
            # Camera is only active on Page 2
            if self.state in ["PAGE2_IDLE", "PAGE2_CAPTURE"]:
                self.live_frame = self.get_cam_frame(684, 456) 

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                    
                # 5. Escape Key listener to exit fullscreen on Pi
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        running = False
                        
                if event.type == pygame.MOUSEBUTTONDOWN:
                    self.handle_click(event.pos)

            # Draw Current State
            if self.state == "PAGE1":
                self.draw_page1()
            elif self.state in ["PAGE2_IDLE", "PAGE2_CAPTURE", "PAGE2_DONE"]:
                self.draw_page2()
            elif self.state == "PAGE3":
                self.draw_page3()
            elif self.state == "PAGE4":
                self.draw_page4()

            pygame.display.flip()

        self.cap.release()
        pygame.quit()

    # --- UI DRAWING METHODS ---

    def draw_button_center(self, text, x_center, y_center, width=237, height=54, radius=28):
        btn_rect = pygame.Rect(0, 0, width, height)
        btn_rect.center = (x_center, y_center)
        pygame.draw.rect(self.screen, WHITE, btn_rect, border_radius=radius)
        text_surf = self.font_btn.render(text, True, BLACK)
        self.screen.blit(text_surf, (btn_rect.centerx - text_surf.get_width()//2, btn_rect.centery - text_surf.get_height()//2))
        return btn_rect

    def draw_button_topleft(self, text, x, y, width=237, height=54, radius=28):
        btn_rect = pygame.Rect(x, y, width, height)
        pygame.draw.rect(self.screen, WHITE, btn_rect, border_radius=radius)
        text_surf = self.font_btn.render(text, True, BLACK)
        self.screen.blit(text_surf, (btn_rect.centerx - text_surf.get_width()//2, btn_rect.centery - text_surf.get_height()//2))
        return btn_rect

    def draw_page1(self):
        self.screen.blit(self.bg1, (0, 0))
        self.btn_go = self.draw_button_center("GO", SCREEN_W//2, 321)

    def draw_page2(self):
        self.screen.blit(self.bg2, (0, 0))
        
        if self.live_frame and self.state != "PAGE2_DONE":
            self.screen.blit(self.live_frame, (88, 60))

        for i, thumb in enumerate(self.captured_thumbnails):
            self.screen.blit(thumb, (776, 60 + (i * 114)))

        if self.state == "PAGE2_CAPTURE":
            current_time = pygame.time.get_ticks()
            
            count_text = self.font_countdown.render(str(self.countdown_val), True, WHITE)
            shadow = self.font_countdown.render(str(self.countdown_val), True, BLACK)
            self.screen.blit(shadow, (430 - count_text.get_width()//2 + 3, 288 - count_text.get_height()//2 + 3))
            self.screen.blit(count_text, (430 - count_text.get_width()//2, 288 - count_text.get_height()//2))

            if current_time - self.last_timer_tick > 1000:
                self.countdown_val -= 1
                self.last_timer_tick = current_time

            if self.countdown_val <= 0:
                self.flash_screen()
                self.take_photo()
                self.capture_count += 1
                if self.capture_count < 4:
                    self.countdown_val = 3
                    self.last_timer_tick = pygame.time.get_ticks()
                else:
                    self.state = "PAGE2_DONE"

        if self.state == "PAGE2_IDLE":
            self.btn_action = self.draw_button_center("START CAPTURE", SCREEN_W//2, 540)
        elif self.state == "PAGE2_DONE":
            self.btn_action = self.draw_button_center("NEXT", SCREEN_W//2, 540)

    def draw_page3(self):
        self.screen.blit(self.bg3, (0, 0))
        self.btn_t1 = self.draw_button_topleft("TEMPLATE 1", 222, 460)
        self.btn_t2 = self.draw_button_topleft("TEMPLATE 2", 564, 460)

    def draw_page4(self):
        self.screen.blit(self.bg4, (0, 0))
        
        if self.preview_strip_surface:
            self.screen.blit(self.preview_strip_surface, (83, 103))
            
        self.btn_proceed = self.draw_button_topleft("PROCEED", 568, 402)
        self.btn_restart = self.draw_button_topleft("RESTART", 568, 486)

    # --- INPUT LOGIC ---

  # --- INPUT LOGIC ---

    def handle_click(self, pos):
        if self.state == "PAGE1":
            if hasattr(self, 'btn_go') and self.btn_go.collidepoint(pos):
                self.state = "PAGE2_IDLE"
                self.captured_thumbnails.clear()
                self.current_session_photos.clear()
                self.capture_count = 0
                
        elif self.state == "PAGE2_IDLE":
            if hasattr(self, 'btn_action') and self.btn_action.collidepoint(pos):
                self.state = "PAGE2_CAPTURE"
                self.countdown_val = 3
                self.last_timer_tick = pygame.time.get_ticks()
                
        elif self.state == "PAGE2_DONE":
            if hasattr(self, 'btn_action') and self.btn_action.collidepoint(pos):
                self.state = "PAGE3"
                
        elif self.state == "PAGE3":
            if hasattr(self, 'btn_t1') and self.btn_t1.collidepoint(pos):
                self.generate_strip("Template1.png", "1")
                self.state = "PAGE4"
            elif hasattr(self, 'btn_t2') and self.btn_t2.collidepoint(pos):
                self.generate_strip("Template2.png", "2")
                self.state = "PAGE4"
                
        elif self.state == "PAGE4":
            if hasattr(self, 'btn_restart') and self.btn_restart.collidepoint(pos):
                self.state = "PAGE1"
            elif hasattr(self, 'btn_proceed') and self.btn_proceed.collidepoint(pos):
                print(f"Preparing to print: {self.current_strip_filename}")
                # Future printing logic goes here
    # --- CORE PROCESSING FUNCTIONS ---

    def flash_screen(self):
        self.screen.fill(WHITE)
        pygame.display.flip()
        time.sleep(0.1)

    def take_photo(self):
        ret, hq_frame = self.cap.read()
        if ret:
            # 6. Mirror the final saved photo so it matches the preview they saw
            hq_frame = cv2.flip(hq_frame, 1)
            
            # Naming format: photo_MMDD_HHMM_num.jpg
            time_str = datetime.now().strftime("%m%d_%H%M")
            filename = os.path.join(self.capture_dir, f"photo_{time_str}_{self.capture_count+1}.jpg")
            cv2.imwrite(filename, hq_frame)
            self.current_session_photos.append(filename)
            
            # Thumbnail creation
            thumb_frame = cv2.resize(hq_frame, (171, 114))
            thumb_frame = cv2.cvtColor(thumb_frame, cv2.COLOR_BGR2RGB)
            thumb_frame = np.swapaxes(thumb_frame, 0, 1)
            self.captured_thumbnails.append(pygame.surfarray.make_surface(thumb_frame))

    def generate_strip(self, template_filename, template_num):
        print("Processing Photo Strip...")
        
        # 1. Base Canvas (The 1200x1800 internal design)
        inner_canvas = Image.new('RGB', (1200, 1800), 'white')
        draw = ImageDraw.Draw(inner_canvas)
        
        # 2. Paste Template
        template_path = os.path.join(self.base_dir, template_filename)
        if os.path.exists(template_path):
            template = Image.open(template_path).convert("RGBA")
            template = template.resize((1200, 1800), Image.Resampling.LANCZOS)
            inner_canvas.paste(template, (0, 0), template)
            
        # 3. Paste 4 Photos
        col_left_x, col_right_x = 50, 650
        y_positions = [100, 450, 800, 1150]
        
        for i in range(4):
            if i < len(self.current_session_photos):
                img = Image.open(self.current_session_photos[i])
                img_cropped = ImageOps.fit(img, (500, 333), Image.Resampling.LANCZOS)
                inner_canvas.paste(img_cropped, (col_left_x, y_positions[i]))
                inner_canvas.paste(img_cropped, (col_right_x, y_positions[i]))

        # 4. Add Timestamp
        try:
            t_font = ImageFont.truetype(self.stamp_font_path, 30)
        except:
            t_font = ImageFont.load_default()
            
        timestamp_str = datetime.now().strftime("%d-%m-%Y                            %H:%M:%S")
        draw.text((col_left_x, 1500), timestamp_str, font=t_font, fill="black")
        draw.text((col_right_x, 1500), timestamp_str, font=t_font, fill="black")

        # --- THE SAFE ZONE ENVELOPE FOR PI ---
        final_canvas = Image.new('RGB', (1200, 1919), 'white')
        # Paste the completed 1200x1800 image onto the larger white background at (33, 56)
        final_canvas.paste(inner_canvas, (0, 56))
        #20, 20

        # 5. Save the Strip (Saving the 1266x1919 final_canvas)
        time_str = datetime.now().strftime("%m%d_%H%M")
        strip_name = f"strip_{template_num}_{time_str}.jpg"
        self.current_strip_filename = os.path.join(self.strip_dir, strip_name)
        final_canvas.save(self.current_strip_filename, quality=95)
        print(f"Strip successfully generated: {self.current_strip_filename}")

        # 6. Create scaled Pygame Surface for Page 4 preview
        preview_img = final_canvas.resize((266, 400), Image.Resampling.LANCZOS)
        mode = preview_img.mode
        size = preview_img.size
        data = preview_img.tobytes()
        py_image = pygame.image.fromstring(data, size, mode)
        self.preview_strip_surface = py_image

        # 7. Move original raw photos to archive
        for photo_path in self.current_session_photos:
            if os.path.exists(photo_path):
                file_name = os.path.basename(photo_path)
                shutil.move(photo_path, os.path.join(self.archive_dir, file_name))
        print("Raw photos moved to archieve/")

if __name__ == "__main__":
    app = PhotoboothApp()
    app.run()