# main_display.py
# - Fullscreen Pygame-UI
# - Kuuntelumoodi: puhe -> lemma -> GIF 
# - Sanastomoodi: napit kaikille TUKIVIITTOMAT-sanoille, klikkaamalla näkyy viittoma
# - ESC = sulje ohjelma siististi
# - M = vaihda kuuntelumoodin ja sanastomoodin välillä
#
#  puuttuvat sanat kirjataan loki.txt-tiedostoon puhe_viittomiksi-moduulissa.

import sys
import time
import threading
from math import ceil
from typing import List, Tuple

import pygame
from PIL import Image

from puhe_viittomiksi import (
    kuuntele_jatkuvasti,
    image_data_queue,
    TUKIVIITTOMAT,
)



IDLE_IMAGE_PATH = "viittomat/idle.png" 

IMAGE_DURATION_SECONDS = 3.0
GIF_SPEED_MULTIPLIER = 1.0
MARGIN_PIXELS = 80

BACKGROUND_COLOR = (255, 255, 255)
TEXT_COLOR = (0, 0, 0)
STATUS_COLOR = (80, 80, 80)
BUTTON_BG = (230, 230, 230)
BUTTON_BG_ACTIVE = (200, 200, 255)
BUTTON_TEXT = (0, 0, 0)

MODE_LISTEN = "listen"
MODE_MANUAL = "manual"

BUTTONS_PER_PAGE = 12  # montako nappia per sivu sanastotilassa


# GIF/kuva framet + skaalaus 

def load_frames(path: str, target_width: int, target_height: int, margin: int = 80
                ) -> Tuple[List[pygame.Surface], List[int]]:
    """
    Lataa GIF- tai muun kuvatiedoston framet ja skaalaa ne automaattisesti
    mahdollisimman isoksi annetulle ruudulle.
    """
    frames: List[pygame.Surface] = []
    frame_durations: List[int] = []

    pil_image = Image.open(path)
    pil_image.seek(0)

    max_w = target_width - 2 * margin
    max_h = target_height - 2 * margin - 120  

    try:
        while True:
            frame = pil_image.convert("RGBA")

            if frame.width == 0 or frame.height == 0:
                scale = 1.0
            else:
                scale = min(max_w / frame.width, max_h / frame.height)
                if scale <= 0:
                    scale = 1.0

            new_size = (int(frame.width * scale), int(frame.height * scale))
            frame = frame.resize(new_size, Image.LANCZOS)

            surf = pygame.image.frombuffer(frame.tobytes(), frame.size, frame.mode)
            frames.append(surf)

            duration = int(pil_image.info.get("duration", 80) * GIF_SPEED_MULTIPLIER)
            if duration <= 0:
                duration = 80
            frame_durations.append(duration)

            pil_image.seek(pil_image.tell() + 1)
    except EOFError:
        pass

    if not frames:
        raise ValueError(f"Ei frameja tiedostossa: {path}")

    return frames, frame_durations


# NAPPI

class Button:
    def __init__(self, rect: pygame.Rect, label: str, active: bool = False):
        self.rect = rect
        self.label = label
        self.active = active

    def draw(self, surface: pygame.Surface, font: pygame.font.Font):
        bg = BUTTON_BG_ACTIVE if self.active else BUTTON_BG
        pygame.draw.rect(surface, bg, self.rect, border_radius=10)
        pygame.draw.rect(surface, (150, 150, 150), self.rect, width=1, border_radius=10)

        text_surf = font.render(self.label, True, BUTTON_TEXT)
        text_rect = text_surf.get_rect(center=self.rect.center)
        surface.blit(text_surf, text_rect)

    def contains(self, pos) -> bool:
        return self.rect.collidepoint(pos)


# PÄÄLOOPPI

def nayta_viittomat():
    pygame.init()
    pygame.display.set_caption("Tukiviittomatulkki – beta")

    screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
    screen_width, screen_height = screen.get_size()

    try:
        title_font = pygame.font.SysFont("Arial", 60, bold=True)
        lemma_font = pygame.font.SysFont("Arial", 64, bold=True)
        status_font = pygame.font.SysFont("Arial", 32)
        button_font = pygame.font.SysFont("Arial", 28)
        mode_font = pygame.font.SysFont("Arial", 28, bold=True)
    except Exception:
        title_font = pygame.font.Font(None, 60)
        lemma_font = pygame.font.Font(None, 64)
        status_font = pygame.font.Font(None, 32)
        button_font = pygame.font.Font(None, 28)
        mode_font = pygame.font.Font(None, 28)

    clock = pygame.time.Clock()

    # Idle-kuva
    try:
        idle_frames, idle_durations = load_frames(
            IDLE_IMAGE_PATH, screen_width, screen_height, margin=MARGIN_PIXELS
        )
    except Exception as e:
        print(f"[PYGAME] Idle-kuvan lataus epäonnistui: {e}")
        idle_frames, idle_durations = [], []

    # Kuuntelusäie aina päällä
    listener_thread = threading.Thread(target=kuuntele_jatkuvasti, daemon=True)
    listener_thread.start()

    # Tila animaatioon
    current_frames: List[pygame.Surface] = idle_frames
    current_durations: List[int] = idle_durations if idle_durations else [80]
    current_lemma: str | None = None
    current_frame_index = 0
    last_frame_switch_ms = pygame.time.get_ticks()
    sign_end_time = 0.0

    status_text = "Odotan puhetta..."
    running = True

    mode = MODE_LISTEN  

    # Sanastonapit 
    all_lemmas = sorted(TUKIVIITTOMAT.keys())
    current_page = 0
    total_pages = max(1, ceil(len(all_lemmas) / BUTTONS_PER_PAGE))

    buttons: list[Button] = []
    prev_page_button: Button | None = None
    next_page_button: Button | None = None

    print("[PYGAME] Aloitettu pääsilmukka.")

    while running:
        
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                if event.key == pygame.K_m:
                    # vaihda moodia
                    if mode == MODE_LISTEN:
                        mode = MODE_MANUAL
                        status_text = "Sanastotila: valitse sana napista."
                        # palauta idle
                        current_frames = idle_frames
                        current_durations = idle_durations if idle_durations else [80]
                        current_lemma = None
                        current_frame_index = 0
                        sign_end_time = 0.0
                    else:
                        mode = MODE_LISTEN
                        status_text = "Kuuntelutila: odotan puhetta."
                        # palauta idle
                        current_frames = idle_frames
                        current_durations = idle_durations if idle_durations else [80]
                        current_lemma = None
                        current_frame_index = 0
                        sign_end_time = 0.0

            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                mouse_pos = event.pos

                # Moodi
                mode_toggle_rect = pygame.Rect(
                    screen_width - 260, MARGIN_PIXELS // 2, 240, 40
                )
                if mode_toggle_rect.collidepoint(mouse_pos):
                    if mode == MODE_LISTEN:
                        mode = MODE_MANUAL
                        status_text = "Sanastotila: valitse sana napista."
                    else:
                        mode = MODE_LISTEN
                        status_text = "Kuuntelutila: odotan puhetta."
                    # reset animaatio
                    current_frames = idle_frames
                    current_durations = idle_durations if idle_durations else [80]
                    current_lemma = None
                    current_frame_index = 0
                    sign_end_time = 0.0

                # Sanastotila
                if mode == MODE_MANUAL:
                    # sivunapit
                    if prev_page_button and prev_page_button.contains(mouse_pos):
                        current_page = max(0, current_page - 1)
                    elif next_page_button and next_page_button.contains(mouse_pos):
                        current_page = min(total_pages - 1, current_page + 1)
                    else:
                        # sananapit
                        for btn in buttons:
                            if btn.contains(mouse_pos):
                                lemma = btn.label.lower()
                                path = TUKIVIITTOMAT.get(lemma)
                                if path:
                                    try:
                                        frames, durations = load_frames(
                                            path,
                                            screen_width,
                                            screen_height,
                                            margin=MARGIN_PIXELS,
                                        )
                                        current_frames = frames
                                        current_durations = durations
                                        current_lemma = lemma.upper()
                                        current_frame_index = 0
                                        last_frame_switch_ms = pygame.time.get_ticks()
                                        sign_end_time = time.time() + IMAGE_DURATION_SECONDS
                                        status_text = f"Näytetään sanakirjasta: {current_lemma}"
                                    except Exception as e:
                                        print(f"[PYGAME] Virhe viittoma-GIFin latauksessa: {e}")
                                        status_text = "Virhe viittoman latauksessa."
                                break

        now = time.time()

        # KUUNTELUTILA 

        if mode == MODE_LISTEN:
            # hae uusi viittoma jonosta, jos aika edellisestä on kulunut
            if now > sign_end_time and not image_data_queue.empty():
                try:
                    lemma, path = image_data_queue.get(block=False)
                except Exception:
                    lemma, path = None, None

                if lemma and path:
                    try:
                        frames, durations = load_frames(
                            path,
                            screen_width,
                            screen_height,
                            margin=MARGIN_PIXELS,
                        )
                        current_frames = frames
                        current_durations = durations
                        current_lemma = lemma.upper()
                        current_frame_index = 0
                        last_frame_switch_ms = pygame.time.get_ticks()
                        sign_end_time = now + IMAGE_DURATION_SECONDS
                        status_text = f"Kuuntelutila: {current_lemma}"
                    except Exception as e:
                        print(f"[PYGAME] Virhe viittoma-GIFin latauksessa: {e}")
                        current_frames = idle_frames
                        current_durations = idle_durations if idle_durations else [80]
                        current_lemma = None
                        status_text = "Virhe viittoman latauksessa – jatkan kuuntelua."

            # jos ei aktiivista viittomaa -> idle
            if now > sign_end_time and current_frames != idle_frames:
                current_frames = idle_frames
                current_durations = idle_durations if idle_durations else [80]
                current_lemma = None

        #ANIMAATIO

        if current_frames:
            current_time_ms = pygame.time.get_ticks()
            duration_ms = current_durations[current_frame_index % len(current_durations)]
            if current_time_ms - last_frame_switch_ms >= duration_ms:
                current_frame_index = (current_frame_index + 1) % len(current_frames)
                last_frame_switch_ms = current_time_ms

        # --- PIIRTO ---

        screen.fill(BACKGROUND_COLOR)

        # Ylästatus
        screen_status = status_font.render(status_text, True, STATUS_COLOR)
        screen.blit(screen_status, (MARGIN_PIXELS, MARGIN_PIXELS // 2))

        # Moodi-toggle-nappi
        mode_label = "Kuuntelumoodi (M)" if mode == MODE_LISTEN else "Sanastomoodi (M)"
        mode_toggle_rect = pygame.Rect(
            screen_width - 260, MARGIN_PIXELS // 2, 240, 40
        )
        pygame.draw.rect(screen, (220, 240, 255), mode_toggle_rect, border_radius=10)
        pygame.draw.rect(screen, (150, 150, 200), mode_toggle_rect, width=1, border_radius=10)
        mode_text_surf = mode_font.render(mode_label, True, (0, 0, 80))
        mode_text_rect = mode_text_surf.get_rect(center=mode_toggle_rect.center)
        screen.blit(mode_text_surf, mode_text_rect)

       
        if current_frames:
            frame_surf = current_frames[current_frame_index % len(current_frames)]
            rect = frame_surf.get_rect(center=(screen_width // 2, screen_height // 2))
            screen.blit(frame_surf, rect)

        # Lemma alas keskelle - tekstinä
        if current_lemma:
            lemma_surf = lemma_font.render(current_lemma, True, TEXT_COLOR)
            lemma_rect = lemma_surf.get_rect(
                center=(screen_width // 2, screen_height - MARGIN_PIXELS)
            )
            screen.blit(lemma_surf, lemma_rect)

        # SANASTONAPIT

        buttons = []
        prev_page_button = None
        next_page_button = None

        if mode == MODE_MANUAL and all_lemmas:
            # nappialue
            area_top = screen_height - 260
            area_left = MARGIN_PIXELS
            area_right = screen_width - MARGIN_PIXELS
            area_width = area_right - area_left
            area_height = 200

            
            pygame.draw.rect(
                screen,
                (245, 245, 245),
                pygame.Rect(area_left, area_top, area_width, area_height),
                border_radius=10,
            )

            start_index = current_page * BUTTONS_PER_PAGE
            end_index = min(len(all_lemmas), start_index + BUTTONS_PER_PAGE)
            lemmas_on_page = all_lemmas[start_index:end_index]

            cols = 4
            rows = ceil(BUTTONS_PER_PAGE / cols)
            if not lemmas_on_page:
                rows = 1

            cell_width = area_width / cols
            cell_height = area_height / rows if rows > 0 else area_height

            for i, lemma in enumerate(lemmas_on_page):
                col_idx = i % cols
                row_idx = i // cols

                x = area_left + col_idx * cell_width + 10
                y = area_top + row_idx * cell_height + 10
                w = cell_width - 20
                h = cell_height - 20

                rect = pygame.Rect(int(x), int(y), int(w), int(h))
                btn = Button(rect, lemma.upper(), active=(lemma.upper() == current_lemma))
                btn.draw(screen, button_font)
                buttons.append(btn)

            # sivutusteksti
            page_info = f"Sivu {current_page + 1}/{total_pages}"
            page_surf = status_font.render(page_info, True, STATUS_COLOR)
            page_rect = page_surf.get_rect(
                midbottom=(screen_width // 2, screen_height - 10)
            )
            screen.blit(page_surf, page_rect)

            # sivunapit (< ja >)
            if total_pages > 1:
                prev_rect = pygame.Rect(
                    area_left, screen_height - 60, 80, 40
                )
                next_rect = pygame.Rect(
                    area_right - 80, screen_height - 60, 80, 40
                )
                prev_page_button = Button(prev_rect, "<")
                next_page_button = Button(next_rect, ">")
                prev_page_button.draw(screen, button_font)
                next_page_button.draw(screen, button_font)

        pygame.display.flip()
        clock.tick(60)

    pygame.quit()
    print("[PYGAME] Ohjelma lopetettu.")
    sys.exit(0)


if __name__ == "__main__":
    nayta_viittomat()

