import tkinter as tk
from tkinter import ttk
import tkinter.messagebox as mbox
import numpy as np
import math
import matplotlib
matplotlib.use("TkAgg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.patches import RegularPolygon, FancyArrowPatch
import matplotlib.image as mpimg
import matplotlib.patches as mpatches
from matplotlib.transforms import Affine2D
from matplotlib import patheffects as pe
from collections import Counter, defaultdict
import harbors
import map_generate
import catan_engine


class CatanApp(tk.Tk):
    def __init__(self, images_base="images"):
        super().__init__()
        self.title("Catan - Izbornik")
        self.geometry("980x760")
        
        self.current_map = None
        self.best_markers = []
        self.current_harbors = []

        # ========== Slike ==========
        try:
            self.resource_images = {
                'Wood': mpimg.imread(f'{images_base}/drvo1.png'),
                'Brick': mpimg.imread(f'{images_base}/cigla1.png'),
                'Sheep': mpimg.imread(f'{images_base}/ovca.png'),
                'Wheat': mpimg.imread(f'{images_base}/psenica1.png'),
                'Stone': mpimg.imread(f'{images_base}/kamen.png'),
                'Desert': mpimg.imread(f'{images_base}/pustinja.png'),
                '3:1':    mpimg.imread(f'{images_base}/luke_31.png'),
                'Wood_harbor':   mpimg.imread(f'{images_base}/luke_drvo1.png'),
                'Brick_harbor':  mpimg.imread(f'{images_base}/luke_cigla1.png'),
                'Sheep_harbor':   mpimg.imread(f'{images_base}/luke_ovca.png'),
                'Wheat_harbor':mpimg.imread(f'{images_base}/luke_zito1.png'),
                'Stone_harbor':  mpimg.imread(f'{images_base}/luke_kamen1.png'),
            }
        except FileNotFoundError as e:
            mbox.showerror("Error", f"Picture is missing: {e}")
            self.destroy()
            return
        self.harbor_images = {}
        for key in ['3:1', 'Wood_harbor', 'Brick_harbor', 'Sheep_harbor', 'Wheat_harbor', 'Stone_harbor']:
            if key in self.resource_images:
                self.harbor_images[key] = self._trim_rgba(self.resource_images[key])

        # ========== Glavni izbornik ==========
        self.menu_frame = ttk.Frame(self, padding=20)
        self.menu_frame.pack(fill="both", expand=True)

        ttk.Label(self.menu_frame, text="Catan - Main Manu",
                  font=("Segoe UI", 18, "bold")).pack(pady=20)

        ttk.Button(self.menu_frame, text="1) Generate map",
                   command=self.show_map_screen).pack(pady=10, ipadx=10, ipady=6)
        ttk.Button(self.menu_frame, text="2) Simulation for best positions",
                   command=self.show_sim_screen).pack(pady=10, ipadx=10, ipady=6)
        ttk.Button(self.menu_frame, text="3) Bot game", 
                   command=self.show_bot_screen).pack(pady=10, ipadx=10, ipady=6)
        ttk.Button(self.menu_frame, text="4) Exit",
                   command=self.destroy).pack(pady=10, ipadx=10, ipady=6)

        # ========== Ekran: Generiranje mape ==========
        self.map_frame = ttk.Frame(self, padding=10)
        self.map_frame.grid_columnconfigure(0, weight=1)
        self.map_frame.grid_rowconfigure(0, weight=1)

        self.fig_map = Figure(figsize=(7.8, 6.6), dpi=100)
        self.ax_map = self.fig_map.add_subplot(111)
        self.ax_map.set_aspect('equal'); self.ax_map.set_axis_off()
        self.canvas_map = FigureCanvasTkAgg(self.fig_map, master=self.map_frame)
        self.canvas_widget_map = self.canvas_map.get_tk_widget()
        self.canvas_widget_map.grid(row=0, column=0, sticky="nsew", padx=10, pady=(10, 6))

        self.btns_frame_map = ttk.Frame(self.map_frame)
        self.btns_frame_map.grid(row=1, column=0, sticky="ew", padx=10, pady=(0, 10))
        self.btns_frame_map.grid_columnconfigure((0,1), weight=0)
        self.btn_generate_again_map = ttk.Button(
            self.btns_frame_map, text="Generate map",
            command=self.generate_and_draw_map_screen
        )
        self.btn_back_to_menu_map = ttk.Button(
            self.btns_frame_map, text="Back to Main Menu",
            command=self.back_to_menu
        )
        self.btn_generate_again_map.pack(side="left", padx=5, ipadx=8, ipady=4)
        self.btn_back_to_menu_map.pack(side="left", padx=5, ipadx=8, ipady=4)

        # ========== Ekran: Simulacija igre ==========
        self.sim_frame = ttk.Frame(self, padding=10)
        self.sim_frame.grid_columnconfigure(0, weight=1)
        self.sim_frame.grid_columnconfigure(1, weight=0)
        self.sim_frame.grid_rowconfigure(0, weight=1)  # red s canvason rastegljiv

        # Canvas (lijevo)
        self.fig_sim = Figure(figsize=(7.8, 6.6), dpi=100)
        self.ax_sim = self.fig_sim.add_subplot(111)
        self.ax_sim.set_aspect('equal'); self.ax_sim.set_axis_off()
        self.canvas_sim = FigureCanvasTkAgg(self.fig_sim, master=self.sim_frame)
        self.canvas_widget_sim = self.canvas_sim.get_tk_widget()
        self.canvas_widget_sim.grid(row=0, column=0, sticky="nsew", padx=(10, 6), pady=(10, 6))

        # Sidebar (desno) — uski stupac
        self.sidebar_sim = ttk.Frame(self.sim_frame)
        self.sidebar_sim.grid(row=0, column=1, sticky="ns", padx=(6, 10), pady=(10, 6))
        self.sidebar_sim.update_idletasks()
        self.sidebar_sim.grid_propagate(False)
        self.sidebar_sim.config(width=160)

        # Elementi u sidebaru: label + VERTIKALNI slider 
        self.rolls_var = tk.IntVar(value=50)
        self.rolls_label = ttk.Label(self.sidebar_sim, text=f"Rollings:\n{self.rolls_var.get()}", justify="center")
        self.rolls_label.pack(pady=(0, 8))

        self.rolls_scale = ttk.Scale(
            self.sidebar_sim, from_=200, to=10,  # veća vrijednost gore (200→10)
            orient='vertical',
            command=lambda v: self._on_scale_change(v), length=280
        )
        self.rolls_scale.set(self.rolls_var.get())
        self.rolls_scale.pack()

        # Donja traka (samo gumbi) 
        self.bottom_frame_sim = ttk.Frame(self.sim_frame, padding=(10, 8))
        self.bottom_frame_sim.grid(row=1, column=0, columnspan=2, sticky="ew")
        self.bottom_frame_sim.grid_columnconfigure(0, weight=1)

        # Desno: gumbi
        right = ttk.Frame(self.bottom_frame_sim)
        right.grid(row=0, column=1, sticky="e")
        self.btn_generate_again_sim = ttk.Button(
            right, text="Generate map",
            command=self.generate_and_draw_sim_screen
        )
        self.btn_calc_best = ttk.Button(
            right, text="Simulate best position (global rollings)",
            command=self.compute_and_mark_best_spot
        )
        self.btn_top5 = ttk.Button(
            right, text="Top 5 positions (unique rollings)",
            command=self.simulate_top5_and_mark
        )
        self.btn_bulk_sim = ttk.Button(
            right,
            text=f"Simulate 100x ({self.rolls_var.get()} rollings)",
            command=self._run_bulk_sim
        )
        self.btn_mark_coast_vertices = ttk.Button(
            self.btns_frame_map, text="Mark edge vertices",
            command=self.mark_coastal_vertices
        )
        self.btn_back_to_menu_sim = ttk.Button(
            right, text="Back to Main Menu",
            command=self.back_to_menu
        )
        self.btn_generate_again_sim.pack(side="left", padx=5, ipadx=8, ipady=4)
        self.btn_calc_best.pack(side="left", padx=5, ipadx=8, ipady=4)
        self.btn_top5.pack(side="left", padx=5, ipadx=8, ipady=4)
        self.btn_bulk_sim.pack(side="left", padx=5, ipadx=8, ipady=4)
        self.btn_mark_coast_vertices.pack(side="left", padx=5, ipadx=8, ipady=4)
        self.btn_back_to_menu_sim.pack(side="left", padx=5, ipadx=8, ipady=4)

        
        # === BOT SCREEN ===
        self.bot_frame = ttk.Frame(self, padding=10)

        # layout: platno lijevo, uski sidebar desno
        self.bot_frame.grid_columnconfigure(0, weight=1)
        self.bot_frame.grid_columnconfigure(1, weight=0)
        self.bot_frame.grid_rowconfigure(0, weight=1)

        # CANVAS (lijevo)
        self.fig_bot = Figure(figsize=(7.8, 6.6), dpi=100)
        self.ax_bot = self.fig_bot.add_subplot(111)
        self.ax_bot.set_aspect('equal'); self.ax_bot.set_axis_off()
        self.canvas_bot = FigureCanvasTkAgg(self.fig_bot, master=self.bot_frame)
        self.canvas_widget_bot = self.canvas_bot.get_tk_widget()
        self.canvas_widget_bot.grid(row=0, column=0, sticky="nsew", padx=(10,6), pady=(10,6))

        # SIDEBAR (desno) — slider bacanja
        self.sidebar_bot = ttk.Frame(self.bot_frame)
        self.sidebar_bot.grid(row=0, column=1, sticky="ns", padx=(6,10), pady=(10,6))
        self.sidebar_bot.update_idletasks()
        self.sidebar_bot.grid_propagate(False)
        self.sidebar_bot.config(width=160)

        self.bot_rolls_var = tk.IntVar(value=50)
        self.bot_rolls_label = ttk.Label(self.sidebar_bot, text=f"Rollings:\n{self.bot_rolls_var.get()}",
                                        justify="center")
        self.bot_rolls_label.pack(pady=(0,8))

        self.bot_rolls_scale = ttk.Scale(
            self.sidebar_bot, from_=200, to=10, orient='vertical', length=280,
            command=lambda v: (self.bot_rolls_var.set(int(float(v))),
                            self.bot_rolls_label.config(text=f"Rollings:\n{self.bot_rolls_var.get()}"))
        )
        self.bot_rolls_scale.set(self.bot_rolls_var.get())
        self.bot_rolls_scale.pack()

        # DONJA TRAKA S GUMBIMA
        bot_bottom = ttk.Frame(self.bot_frame, padding=(10,8))
        bot_bottom.grid(row=1, column=0, columnspan=2, sticky="ew")
        bot_bottom.grid_columnconfigure(0, weight=1)

        left_bot = ttk.Frame(bot_bottom)
        left_bot.grid(row=0, column=0, sticky="w")
        ttk.Label(left_bot, text="Goal WP:").pack(side="left", padx=(0,6))
        self.target_vp_var = tk.IntVar(value=10)
        ttk.Entry(left_bot, textvariable=self.target_vp_var, width=5).pack(side="left")

        right_bot = ttk.Frame(bot_bottom)
        right_bot.grid(row=0, column=1, sticky="e")

        self.btn_generate_again_bot = ttk.Button(
            right_bot, text="Generate map", command=self.generate_and_draw_bot_screen
        )
        self.btn_best4 = ttk.Button(
            right_bot, text="Best settlements (4 players)", command=self.show_best_settlements_four
        )
        self.btn_play_bot = ttk.Button(
            right_bot, text="Bot-game (simulate to the end)", command=self.run_bot_game
        )
        self.btn_back_to_menu_bot = ttk.Button(
            right_bot, text="Back to Main Menu", command=self.back_to_menu
        )

        self.btn_generate_again_bot.pack(side="left", padx=5, ipadx=8, ipady=4)
        self.btn_best4.pack(side="left", padx=5, ipadx=8, ipady=4)
        self.btn_play_bot.pack(side="left", padx=5, ipadx=8, ipady=4)
        self.btn_back_to_menu_bot.pack(side="left", padx=5, ipadx=8, ipady=4)
        
        # ========== Stanje ==========
        self.current_map = None
        self.best_marker = []

    # ----------------------------
    #   Prikaz ekrana / navigacija
    # ----------------------------
    def show_map_screen(self):
        self.sim_frame.pack_forget()
        self.menu_frame.pack_forget()
        self.map_frame.pack(fill="both", expand=True)
        self.generate_and_draw_map_screen()

    def show_sim_screen(self):
        self.map_frame.pack_forget()
        self.menu_frame.pack_forget()
        self.sim_frame.pack(fill="both", expand=True)
        self.generate_and_draw_sim_screen()

    def back_to_menu(self):
        self.map_frame.pack_forget()
        self.sim_frame.pack_forget()
        self.bot_frame.pack_forget()
        self.menu_frame.pack(fill="both", expand=True)

    # ----------------------------
    #   Generiranje i crtanje mapa
    # ----------------------------
    def generate_and_draw_map_screen(self):
        catan_map = map_generate.create_hexagons_with_resources()
        catan_map = map_generate.assign_numbers_to_map_improved(catan_map)
        self.current_map = catan_map
        game_graph = catan_engine.create_game_graph(self.current_map)
        self.current_harbors = harbors.generate_harbors(self.current_map, game_graph)
        self._draw_catan_on_axes(self.ax_map, catan_map, self.resource_images, self.current_harbors)
        self.fig_map.canvas.draw_idle()

    def generate_and_draw_sim_screen(self):
        if self.best_marker is not None:
            try:
                self.best_marker.remove()
            except Exception:
                pass
            self.best_marker = None

        catan_map = map_generate.create_hexagons_with_resources()
        catan_map = map_generate.assign_numbers_to_map_improved(catan_map)
        self.current_map = catan_map
        game_graph = catan_engine.create_game_graph(self.current_map)
        self.current_harbors = harbors.generate_harbors(self.current_map, game_graph)
        self._draw_catan_on_axes(self.ax_sim, catan_map, self.resource_images, self.current_harbors)
        self.fig_sim.canvas.draw_idle()
        
    def _trim_rgba(self, img, alpha_thresh=5):
        if img.ndim == 3 and img.shape[2] == 4:  # RGBA
            alpha = img[:, :, 3]
            mask = alpha > alpha_thresh
            if not mask.any():
                return img  # sve prozirno, nemoj dirati
            rows = np.where(mask.any(axis=1))[0]
            cols = np.where(mask.any(axis=0))[0]
            r0, r1 = rows[0], rows[-1] + 1
            c0, c1 = cols[0], cols[-1] + 1
            return img[r0:r1, c0:c1, :]
        return img  # nije RGBA—ostavi kako je


    # ----------------------------
    #   Izračun najboljeg vrha
    # ----------------------------
    def compute_and_mark_best_spot(self):
        if not self.current_map:
            mbox.showwarning("Warning", "First generate map.")
            return

        rolls = int(self.rolls_var.get())
        
        if self.best_markers:
            for marker in self.best_markers:
                try:
                    marker.remove()
                except Exception:
                    pass
            self.best_markers = []

        game_graph = catan_engine.create_game_graph(self.current_map)
        best_spots  = catan_engine.find_best_spots(game_graph, num_rolls=rolls)

        total_summary_lines = []
        
        for best_key, total_hits, per_hex_counts in best_spots:
            vx, vy = self._vertex_pixel_from_key(best_key)
            marker, = self.ax_sim.plot(
                [vx], [vy],
                marker='o', markersize=16,
                markeredgecolor='black',
                markerfacecolor='red',
                zorder=3
            )
            self.best_markers.append(marker)
        
            spot_lines = [f"--- Vertice on position: ({round(vx, 2)}, {round(vy, 2)}) ---", f"Total hits: {total_hits}"]
            for h, count in per_hex_counts.items():
                spot_lines.append(f"- Resource: {h.resource}, number: {h.number}, won: {count} resource")
            total_summary_lines.append("\n".join(spot_lines))
        
        self.fig_sim.canvas.draw_idle()
        
        final_message = f"Simulate with {rolls} rollings. \n\nBest positions:\n\n" + "\n\n".join(total_summary_lines)
        mbox.showinfo("Best positions", final_message)
        
    def simulate_top5_and_mark(self):
        if not self.current_map:
            mbox.showwarning("Warning", "First generate map.")
            return

        rolls = int(self.rolls_var.get())

        # Očisti stare markere ako ih ima
        if self.best_markers:
            for m in self.best_markers:
                try:
                    m.remove()
                except Exception:
                    pass
            self.best_markers = []

        # 1) Pozovi novu funkciju koja simulira svaki vrh posebno
        ranked_results = catan_engine.simulate_and_rank_all_vertices(
            catan_engine.create_game_graph(self.current_map),
            rolls
        )

        if not ranked_results:
            mbox.showinfo("Result", "No valid vertices to show.")
            return

        # 2) Uzmi TOP 5 rezultata
        top5 = ranked_results[:5]

        # 3) Oznaci na mapi i pripremi poruku
        summary_lines = [f"Simulated with {rolls} rollings for every position.", ""]
        
        for rank, item in enumerate(top5, start=1):
            vkey = item['key']
            total_hits = item['total_yield']
            per_hex = item['per_hex_counts']
            
            vx, vy = self._vertex_pixel_from_key(vkey)

            # kružić marker
            marker_plot, = self.ax_sim.plot(
                [vx], [vy],
                marker='o', markersize=16,
                markeredgecolor='black',
                markerfacecolor='red',
                zorder=3
            )
            # broj ranka iznad markera (1–5)
            marker_label = self.ax_sim.text(
                vx, vy + 0.18, str(rank),
                ha='center', va='bottom',
                fontsize=11, fontweight='bold',
                color='white', zorder=4
            )
            self.best_markers.extend([marker_plot, marker_label])

            # razrada po susjednim heksovima (sortirano po doprinosu)
            per_hex_sorted = sorted(per_hex.items(), key=lambda kv: kv[1], reverse=True)

            summary_lines.append(
                f"{rank}) Position: ({round(vx, 2)}, {round(vy, 2)}) — Total hits: {total_hits}"
            )
            for h, cnt in per_hex_sorted:
                summary_lines.append(f"   - Resource: {h.resource}, number: {h.number}, won: {cnt}")

            summary_lines.append("")  # prazna linija između unosa

        self.fig_sim.canvas.draw_idle()
        mbox.showinfo("Top 5 positions (global simulations)", "\n".join(summary_lines))
        
    def mark_coastal_vertices(self):
        """
        Pronalazi i označava sve rubne vrhove na mapi crvenim točkama,
        rotira numeraciju tako da START vrh bude #1, te prikazuje popis.
        """
        if not self.current_map:
            mbox.showwarning("Warning", "First generate map.")
            return

        # Očisti stare markere
        if self.best_markers:
            for marker in self.best_markers:
                try:
                    marker.remove()
                except Exception:
                    pass
            self.best_markers = []

        # Kreiraj game graph i pronađi rubne vrhove
        game_graph = catan_engine.create_game_graph(self.current_map)
        coastal_vertices = catan_engine.find_coastal_vertices(game_graph)

        if not coastal_vertices:
            mbox.showinfo("Info", "No edge vertices found.")
            return

        # Dohvati START vrh od harbors.generate_harbors (ako postoji)
        try:
            anchor_key = harbors.get_last_anchor_vertex_key()
        except AttributeError:
            anchor_key = None

        # Sortiramo po kutu (kružni redoslijed kao i inače)
        coastal_vertices.sort(
            key=lambda v_key: math.atan2(
                self._vertex_pixel_from_key(v_key)[1],
                self._vertex_pixel_from_key(v_key)[0]
            )
        )

        # Ako znamo START vrh i on je u listi, rotiramo listu da on postane prvi (#1)
        if anchor_key is not None and anchor_key in coastal_vertices:
            idx = coastal_vertices.index(anchor_key)
            if idx != 0:
                coastal_vertices = coastal_vertices[idx:] + coastal_vertices[:idx]
            anchor_is_first = True
        else:
            anchor_is_first = False  # nema informaciju o START-u ili nije u listi

        # Pripremi popis za prikaz u poruci
        vertex_list_lines = ["Numbered list of edge vertices (rotated so that START = #1):"]

        # Iscrtavanje točaka, brojeva i START naglaska
        for i, vertex_key in enumerate(coastal_vertices):
            vx, vy = self._vertex_pixel_from_key(vertex_key)

            # Crveni marker na vrhu
            marker_plot, = self.ax_map.plot(
                [vx], [vy],
                marker='o', markersize=12,
                markeredgecolor='black',
                markerfacecolor='red',
                zorder=5
            )
            self.best_markers.append(marker_plot)

            # Broj iznad točke (počinje od 1)
            marker_label = self.ax_map.text(
                vx, vy + 0.15, str(i + 1),
                ha='center', va='bottom',
                fontsize=10, fontweight='bold', color='black',
                bbox=dict(boxstyle="round,pad=0.15", fc='white', ec='black', lw=0.8),
                zorder=6
            )
            self.best_markers.append(marker_label)

            # Ako je ovo START (#1), dodatno naglasi
            if i == 0 and anchor_is_first:
                start_ring, = self.ax_map.plot(
                    [vx], [vy],
                    marker='o', markersize=18,
                    markeredgecolor='gold', markerfacecolor='none',
                    linewidth=2.4, zorder=7
                )
                start_label = self.ax_map.text(
                    vx, vy - 0.28, "START",
                    ha='center', va='top',
                    fontsize=9, fontweight='bold', color='gold',
                    bbox=dict(boxstyle="round,pad=0.12", fc='black', ec='gold', lw=1.0),
                    zorder=8
                )
                self.best_markers.extend([start_ring, start_label])

            # Dodaj u tekstualni popis
            vertex_list_lines.append(f"Vrh br. {i+1}: ({round(vx, 2)}, {round(vy, 2)})")

        # Ako nismo imali START informaciju, dodaj napomenu
        if not anchor_is_first:
            vertex_list_lines.append("")
            vertex_list_lines.append("Note: START vertex not specified or not found; numbering not rotated.")

        self.fig_map.canvas.draw_idle()

        final_message = "\n".join(vertex_list_lines)
        mbox.showinfo(
            "Edge vertices",
            f"Founded and marked {len(coastal_vertices)} edge vertices.\n\n" + final_message
        )

    # ----------------------------
    #   Pomoćne
    # ----------------------------
    def _on_scale_change(self, v):
        v_int = int(float(v))
        self.rolls_var.set(v_int)
        self.rolls_label.config(text=f"Rollings: {v_int}")
        if hasattr(self, "btn_bulk_sim"):
            self.btn_bulk_sim.config(text=f"Simulate 100x ({v_int} rollings)")

    def _draw_catan_on_axes(self, ax, catan_map, resource_images, harbors_list=None):
        ax.clear()
        ax.set_aspect('equal')
        ax.set_axis_off()

        # (1) Heksovi + priprema centara heksova (za poravnanje luka)
        hex_centers = []  # lista (h, hx, hy) radi najbližeg "inland" heksa
        for h in catan_map:
            x, y = map_generate.cube_to_flat_top_pixel(h.coords[0], h.coords[1])
            hex_centers.append((h, x, y))

            # teksture resursa
            extent = [x - 0.95, x + 0.95, y - 0.95, y + 0.95]
            ax.imshow(resource_images[h.resource], extent=extent, zorder=0)

            # rub heksa
            hex_border = RegularPolygon(
                (x, y), numVertices=6, radius=1,
                orientation=np.radians(0),
                facecolor='none', edgecolor='black',
                linewidth=1.5, zorder=1
            )
            ax.add_patch(hex_border)

            # broj na heksu
            if h.number is not None:
                color = 'red' if h.number in (6, 8) else 'black'
                ax.text(
                    x, y, str(h.number), ha='center', va='center',
                    fontsize=12, fontweight='bold', color=color, zorder=2
                )
        xs = [map_generate.cube_to_flat_top_pixel(h.coords[0], h.coords[1])[0] for h in catan_map]
        ys = [map_generate.cube_to_flat_top_pixel(h.coords[0], h.coords[1])[1] for h in catan_map]
        minx, maxx = min(xs), max(xs)
        miny, maxy = min(ys), max(ys)

        center_x = (minx + maxx) / 2
        center_y = (miny + maxy) / 2
        radius = max(maxx - center_x, maxy - center_y) + 1.25
        
        for h in catan_map:
            x, y = map_generate.cube_to_flat_top_pixel(h.coords[0], h.coords[1])
            
            # Bijeli heksagon ispod svega
            bg_hex_patch = RegularPolygon(
                (x, y), numVertices=6, radius=1,
                facecolor="#af874eff",
                edgecolor='none',
                zorder=-80
            )
            ax.add_patch(bg_hex_patch)

        sea_rgb = '#42a2d5'

        # 3) Pozadinski plavi heksagon (ispod svega ostalog)
        bg_hex = RegularPolygon(
            (center_x, center_y),  # centar heksagona
            numVertices=6,         # 6 stranica (heksagon)
            radius=radius+1.5,  
            orientation=np.radians(30),
            facecolor=sea_rgb,     # boja pozadine (morska)
            # edgecolor=_mix(sea_rgb, 0.6), # tamniji rub
            linewidth=2.0,
            zorder=-100
        )
        ax.add_patch(bg_hex)
        
        # (2) Luke — dva mostića iz vrhova; brod poravnat pravcem
        #          (centar inland heksa koji sadrži oba vrha) -> (sredina vrhova)
        if harbors_list:
            for hb in harbors_list:
                # --- vrhovi luke i sredina ---
                (keyA, (vxA, vyA)), (keyB, (vxB, vyB)) = hb.endpoints
                midx, midy = (vxA + vxB) / 2.0, (vyA + vyB) / 2.0

                # --- dohvati centar "inland" heksa (onaj koji sadrži oba vrha) ---
                def _try_anchor_center():
                    anchor = getattr(hb, 'anchor', None)
                    try:
                        if anchor is None:
                            return None
                        if hasattr(anchor, 'coords') and anchor.coords is not None:
                            aq, ar, _ = anchor.coords
                            return map_generate.cube_to_flat_top_pixel(aq, ar)
                        if isinstance(anchor, (tuple, list)) and len(anchor) >= 2:
                            aq, ar = anchor[0], anchor[1]
                            return map_generate.cube_to_flat_top_pixel(aq, ar)
                    except Exception:
                        pass
                    return None

                anchor_center = _try_anchor_center()
                if anchor_center is not None:
                    cx_hex, cy_hex = anchor_center
                else:
                    _, cx_hex, cy_hex = min(
                        hex_centers,
                        key=lambda tup: (tup[1] - midx) ** 2 + (tup[2] - midy) ** 2
                    )

                # --- smjer (centar inland heksa -> sredina vrhova) ---
                dirx, diry = (midx - cx_hex), (midy - cy_hex)
                dlen = math.hypot(dirx, diry) or 1e-9
                dirx, diry = dirx / dlen, diry / dlen

                # --- kružići na vrhovima luke ---
                ax.plot([vxA], [vyA], marker='o', markersize=6,
                        markeredgecolor='black', markerfacecolor='white', zorder=10)
                ax.plot([vxB], [vyB], marker='o', markersize=6,
                        markeredgecolor='black', markerfacecolor='white', zorder=10)

                # --- veličina/odmak broda (računamo cilj prije crtanja mostića) ---
                BASE_DIST  = 0.45 + 0.35  # dock_len + 0.35
                EXTRA_DIST = 0.25         # dodatni odmak
                boat_dist  = BASE_DIST + EXTRA_DIST
                bx, by = midx + dirx * boat_dist, midy + diry * boat_dist  # CENTAR SLIKE BRODA

                # --- parametri mostića ---
                dock_len   = 0.45
                start_off  = 0.06
                dock_width = 0.16
                rung_count = 3
                rung_margin= 0.01

                def draw_dock_pointing_to(vx, vy, tx_b, ty_b):
                    """
                    Nacrtaj mali 'mol' iz (vx,vy) USMJEREN PREMA (tx_b,ty_b).
                    Os ljestvi = u = norm(v -> brod), poprečne daske = p = rot(u, +90°)
                    """
                    ux, uy = (tx_b - vx), (ty_b - vy)
                    ulen = math.hypot(ux, uy) or 1e-9
                    ux, uy = ux / ulen, uy / ulen

                    # poprečni vektor (lijevo-desno) za širinu molića
                    px, py = -uy, ux

                    # početak malo odmaknut iz vrha u smjeru prema brodu
                    sx, sy = vx + ux * start_off, vy + uy * start_off

                    # dvije paralelne "sine"
                    r1s = (sx + px*(+dock_width/2), sy + py*(+dock_width/2))
                    r2s = (sx + px*(-dock_width/2), sy + py*(-dock_width/2))
                    r1e = (r1s[0] + ux*dock_len, r1s[1] + uy*dock_len)
                    r2e = (r2s[0] + ux*dock_len, r2s[1] + uy*dock_len)

                    ax.plot([r1s[0], r1e[0]], [r1s[1], r1e[1]],
                            linewidth=4.0, solid_capstyle='round',
                            color='saddlebrown', zorder=11)
                    ax.plot([r2s[0], r2e[0]], [r2s[1], r2e[1]],
                            linewidth=4.0, solid_capstyle='round',
                            color='saddlebrown', zorder=11)

                    # poprečne daske (okomite na os ljestvi, odnosno po p-vektoru)
                    for i in range(1, rung_count + 1):
                        frac = i / (rung_count + 1)
                        rx = sx + ux * (dock_len * frac)
                        ry = sy + uy * (dock_len * frac)
                        x1 = rx + px*(+dock_width/2 - rung_margin)
                        y1 = ry + py*(+dock_width/2 - rung_margin)
                        x2 = rx + px*(-dock_width/2 + rung_margin)
                        y2 = ry + py*(-dock_width/2 + rung_margin)
                        ax.plot([x1, x2], [y1, y2],
                                linewidth=2.6, solid_capstyle='round',
                                color='peru', zorder=12)

                # --- mostići iz oba vrha, svaki cilja CENTAR SLIKE BRODA ---
                draw_dock_pointing_to(vxA, vyA, bx, by)
                draw_dock_pointing_to(vxB, vyB, bx, by)

                # --- PNG slika luke (NE rotira se), jedna zajednička veličina, centar (bx,by) ---
                boat_key = '3:1' if hb.type == '3:1' else f'{hb.type}_harbor'
                src_dict = getattr(self, 'harbor_images', {}) or resource_images
                if boat_key in src_dict:
                    boat_img = src_dict[boat_key]

                    BASE_H, BASE_W = 0.95, 0.55
                    TARGET_SCALE = 2.0
                    WIDEN_X = 1.15
                    boat_h = BASE_H * TARGET_SCALE
                    boat_w = BASE_W * TARGET_SCALE * WIDEN_X

                    extent = [bx - boat_w/2, bx + boat_w/2,
                            by - boat_h/2, by + boat_h/2]
                    ax.imshow(boat_img, extent=extent, zorder=13)

        ax.autoscale_view()
        
    def show_best_settlements_four(self):
        if not self.current_map:
            mbox.showwarning("Best settlements", "First generate map.")
            return

        # koliko bacanja: slider u bot ekranu ako postoji, inače slider iz simulacije
        rolls_per_trial = (int(self.bot_rolls_var.get())
                        if hasattr(self, "bot_rolls_var")
                        else (int(self.rolls_var.get()) if hasattr(self, "rolls_var") else 50))
        total_rolls = int(rolls_per_trial) * 100

        # očisti markere
        if getattr(self, "best_markers", None):
            for m in self.best_markers:
                try:
                    m.remove()
                except Exception:
                    pass
        self.best_markers = []

        neighbors, _ = catan_engine.build_vertex_neighbors(self.game_graph)

        # --- DFS najkraći put (za početnu cestu) ---
        def _dfs_path(start_vk, goal_vk):
            if start_vk == goal_vk:
                return [start_vk]
            seen = {start_vk}
            parent = {}
            stack = [start_vk]
            while stack:
                v = stack.pop()
                if v == goal_vk:
                    break
                for nb in neighbors[v]:
                    if nb in seen:
                        continue
                    seen.add(nb); parent[nb] = v; stack.append(nb)
            if goal_vk != start_vk and goal_vk not in parent:
                return None
            path = [goal_vk]
            while path[-1] != start_vk:
                path.append(parent[path[-1]])
            path.reverse()
            return path

        # helperi iz enginea
        legal_fn = catan_engine._legal_settlement_sites_distance_rule
        score_fn = lambda vk: catan_engine._vertex_gain(vk, self.game_graph)
        mk_edge = catan_engine._edge

        # redoslijed drafta + boje
        order = [0,1,2,3,3,2,1,0]
        colors = ['white', 'dodgerblue', 'orange', 'crimson']
        color_names = ['White', 'Blue', 'Orange', 'Red']

        def _plot_settlement(vk, color, label_text=None):
            x, y = self._vertex_pixel_from_key(vk)

            # halo za bijelog
            if color == 'white':
                halo, = self.ax_bot.plot([x],[y], marker='o', markersize=20,
                                        markerfacecolor='none', markeredgecolor='black',
                                        linewidth=2.2, zorder=18)
                self.best_markers.append(halo)

            # selo (točka)
            dot, = self.ax_bot.plot([x],[y], marker='o', markersize=14,
                                    markeredgecolor='black', markerfacecolor=color, zorder=19)
            self.best_markers.append(dot)

            # broj iznad sela – stvarni redoslijed postavljanja
            if label_text is not None:
                txt = self.ax_bot.annotate(
                    str(label_text), (x, y),
                    xytext=(0, 12), textcoords='offset points',
                    ha='center', va='bottom',
                    fontsize=11, fontweight='bold', color='black',
                    zorder=20
                )
                txt.set_path_effects([pe.withStroke(linewidth=2.5, foreground='white')])
                self.best_markers.append(txt)

        def _plot_road(e, color):
            v1, v2 = list(e)
            x1, y1 = self._vertex_pixel_from_key(v1)
            x2, y2 = self._vertex_pixel_from_key(v2)
            line, = self.ax_bot.plot([x1,x2],[y1,y2], linewidth=5.5, solid_capstyle='round',
                                    color=color, alpha=0.95, zorder=5)
            self.best_markers.append(line)

        # --- odabir sela po skoru + brojčano labeliranje redoslijeda ---
        taken = set()
        settlements_by_player = [[] for _ in range(4)]
        roads_by_player = [set() for _ in range(4)]
        labels_by_vertex = {}
        placements = []           # [(pid, vkey), ...]
        placement_idx = 0         # globalni redoslijed 1..8

        for pid in order:
            legal = legal_fn(self.game_graph, taken)
            if not legal:
                break
            pick = max(legal, key=score_fn)
            settlements_by_player[pid].append(pick)
            placements.append((pid, pick))
            taken.add(pick)

            placement_idx += 1
            labels_by_vertex[pick] = placement_idx

            # jedna cesta prema idućem najboljem
            legal_next = legal_fn(self.game_graph, taken)
            if legal_next:
                target = max(legal_next, key=score_fn)
                path = _dfs_path(pick, target)
                if path and len(path) >= 2:
                    e = mk_edge(path[0], path[1])
                    roads_by_player[pid].add(e)

        # nacrtaj
        for pid, col in enumerate(colors):
            for vk in settlements_by_player[pid]:
                _plot_settlement(vk, col, label_text=labels_by_vertex.get(vk))
            for e in roads_by_player[pid]:
                _plot_road(e, col)

        self.fig_bot.canvas.draw_idle()

        # ======= REALIZIRANA simulacija prinosa (umjesto očekivane) =======
        try:
            sim = catan_engine.simulate_settlement_yields(
                self.game_graph,
                placements=placements,
                total_rolls=total_rolls,
                seed=None,
                sample_every=max(1, total_rolls // 200),
            )
        except Exception as e:
            print("Sim curves error:", e)
            sim = None

        # --- ispis (koristi realizirane countere iz sim) ---
        ORDER = ('Wood','Brick','Sheep','Wheat','Stone')

        def _fmt_counter_ints(d):
            vals = {k: int(d.get(k, 0)) for k in ORDER}
            if sum(vals.values()) == 0:
                return ", ".join(f"{k}=0" for k in ORDER)
            parts = [f"{k}={vals[k]}" for k in ORDER if vals[k] > 0]
            for k, v in d.items():
                if k not in ORDER and int(v) > 0:
                    parts.append(f"{k}={int(v)}")
            return ", ".join(parts)

        msg = [
            "Best settlements (4 players) — Simulated",
            f"Rollings: {total_rolls}",
            "",
        ]

        if sim is not None:
            finals = sim.get("final_by_player", [])
            for pid in range(4):
                lab = f"Player {pid+1} ({color_names[pid]})"
                lines = []
                ukupno_player = 0
                if pid < len(finals):
                    for i, cnt in enumerate(finals[pid], 1):
                        per_settle_total = sum(int(v) for v in cnt.values())
                        ukupno_player += per_settle_total
                        lines.append(f"  Settlement {i}: {_fmt_counter_ints(cnt)}  (total: {per_settle_total})")
                msg.append(lab + ":")
                msg.extend(lines if lines else ["  —"])
                if lines:
                    msg.append(f"  Total resources: {ukupno_player}")
                msg.append("")

            # grafovi
            self._show_best4_realized_curves(sim)
            self._show_best4_totals(sim)
        else:
            msg.append("(Error in yield simulation — graphs skipped.)")

        mbox.showinfo("Best settlements (4 players) — result", "\n".join(msg))



        
    def _run_bulk_sim(self):
        """
        100 trialova x N bacanja (N sa slidera), ista bacanja za sve vrhove.
        Označi Top-5 na mapi i prikaži histogram.
        """
        try:
            if not self.current_map:
                mbox.showwarning("Simulation", "Map in not generated.")
                return

            game_graph = getattr(self, "game_graph", None)
            if game_graph is None:
                self.game_graph = catan_engine.create_game_graph(self.current_map)
                game_graph = self.game_graph

            trials = 100
            rolls_per_trial = int(self.rolls_var.get())

            result = catan_engine.simulate_trials(
                game_graph, trials=trials, rolls_per_trial=rolls_per_trial
            )

            # --- očisti stare markere ---
            if self.best_markers:
                for m in self.best_markers:
                    try:
                        m.remove()
                    except Exception:
                        pass
                self.best_markers = []

            # --- označi TOP-5 na mapi ---
            for rank, (vk, total) in enumerate(result["top5"], start=1):
                vx, vy = self._vertex_pixel_from_key(vk)

                marker_plot, = self.ax_sim.plot(
                    [vx], [vy],
                    marker='o', markersize=16,
                    markeredgecolor='black',
                    markerfacecolor='red',
                    zorder=3
                )
                marker_label = self.ax_sim.text(
                    vx, vy + 0.18, str(rank),
                    ha='center', va='bottom',
                    fontsize=11, fontweight='bold',
                    color='white', zorder=4
                )
                self.best_markers.extend([marker_plot, marker_label])

            self.fig_sim.canvas.draw_idle()

            # --- tekstualni izvještaj ---
            lines = []
            lines.append(f"TOP 5 positions (total {trials}×{rolls_per_trial} rollings):")
            for i, (vk, total) in enumerate(result["top5"], start=1):
                try:
                    px, py = map_generate.get_vertex_pixel_from_key(vk)
                    lines.append(f"  {i}. vrh @ ({px:.2f}, {py:.2f})  →  {total}")
                except Exception:
                    lines.append(f"  {i}. {vk}  →  {total}")

            lines.append("")
            lines.append("Frequency of sums (2-12):")
            sum_hist = 0
            for s in range(2, 13):
                cnt = result['dice_hist'].get(s, 0)
                sum_hist += cnt
                lines.append(f"  {s}: {cnt}")
            lines.append("")
            lines.append(f"Total rollings (check): {sum_hist} (expected {result['total_rolls']})")

            mbox.showinfo("Simulations results", "\n".join(lines))
            self._show_dice_histogram(result["dice_hist"],
                          trials=trials,
                          rolls_per_trial=rolls_per_trial,
                          title="Simulations — histogram",
                          reuse_key="sim")


        except Exception as e:
            mbox.showerror("Error", f"Something went wrong:\n{e}")


    def show_bot_screen(self):
        self.map_frame.pack_forget()
        self.sim_frame.pack_forget()
        self.menu_frame.pack_forget()
        self.bot_frame.pack(fill="both", expand=True)
        self.generate_and_draw_bot_screen()

    def generate_and_draw_bot_screen(self):
        catan_map = map_generate.create_hexagons_with_resources()
        catan_map = map_generate.assign_numbers_to_map_improved(catan_map)
        self.current_map = catan_map
        self.game_graph = catan_engine.create_game_graph(self.current_map)
        self.current_harbors = harbors.generate_harbors(self.current_map, self.game_graph)
        self._draw_catan_on_axes(self.ax_bot, catan_map, self.resource_images, self.current_harbors)
        self.fig_bot.canvas.draw_idle()
        
    def run_bot_game(self):
        if not self.current_map:
            mbox.showwarning("Bot-game", "First generate map.")
            return

        # ako nemaš već graf na bot ekranu, osiguraj ga
        if not hasattr(self, "game_graph") or self.game_graph is None:
            self.game_graph = catan_engine.create_game_graph(self.current_map)

        target_vp = max(3, int(self.target_vp_var.get()))

        # Pokreni simulaciju bota (bez ručnog odabira lopova)
        result = catan_engine.simulate_bot_to_vp(
            self.current_map,
            self.game_graph,
            self.current_harbors,
            target_vp=target_vp
            # on_user_robber_choice=self._ui_pick_robber_hex  # (namjerno isključeno)
        )

        # Očisti stare markere/linije s bot platna
        if self.best_markers:
            for m in self.best_markers:
                try:
                    m.remove()
                except Exception:
                    pass
            self.best_markers = []

        # -----------------
        # CRTANJE PREKO MAPE
        # -----------------
        roads = result.get("roads", set())
        start_roads = result.get("start_roads", set())

        # 1) Ceste
        for e in roads:
            try:
                v1, v2 = list(e)
                x1, y1 = self._vertex_pixel_from_key(v1)
                x2, y2 = self._vertex_pixel_from_key(v2)
                if e in start_roads:
                    # početna cesta: bijela, deblja
                    line, = self.ax_bot.plot(
                        [x1, x2], [y1, y2],
                        linewidth=6.5, solid_capstyle='round',
                        color='white', zorder=5
                    )
                else:
                    # ostale ceste: smeđe
                    line, = self.ax_bot.plot(
                        [x1, x2], [y1, y2],
                        linewidth=5.5, solid_capstyle='round',
                        color='saddlebrown', alpha=0.95, zorder=5
                    )
                self.best_markers.append(line)
            except Exception:
                continue

        # 2) Sela / Gradovi
        start_settlements = result.get("start_settlements", set())

        for vkey in result.get("settlements", set()):
            x, y = self._vertex_pixel_from_key(vkey)
            if vkey in start_settlements:
                halo, = self.ax_bot.plot(
                    [x], [y],
                    marker='o', markersize=20,
                    markerfacecolor='none', markeredgecolor='white',
                    linewidth=2.8, zorder=6.8
                )
                self.best_markers.append(halo)
            dot, = self.ax_bot.plot(
                [x], [y],
                marker='o', markersize=14,
                markeredgecolor='black', markerfacecolor='red',
                zorder=7
            )
            self.best_markers.append(dot)

        for vkey in result.get("cities", set()):
            x, y = self._vertex_pixel_from_key(vkey)
            if vkey in start_settlements:
                halo, = self.ax_bot.plot(
                    [x], [y],
                    marker='o', markersize=22,
                    markerfacecolor='none', markeredgecolor='white',
                    linewidth=3.0, zorder=7.2
                )
                self.best_markers.append(halo)
            dot, = self.ax_bot.plot(
                [x], [y],
                marker='o', markersize=16,
                markeredgecolor='black', markerfacecolor='gold',
                zorder=7.4
            )
            self.best_markers.append(dot)

        # 3) Lopov
        robber_hex = result.get("robber_hex", None)
        if robber_hex is not None:
            q, r, _ = robber_hex.coords
            rx, ry = map_generate.cube_to_flat_top_pixel(q, r)
            robber_marker, = self.ax_bot.plot(
                [rx], [ry],
                marker='o', markersize=18,
                markeredgecolor='white', markerfacecolor='black',
                linewidth=1.2, zorder=9
            )
            robber_label = self.ax_bot.text(
                rx, ry, "R",
                ha='center', va='center',
                fontsize=12, fontweight='bold',
                color='white', zorder=10
            )
            self.best_markers.extend([robber_marker, robber_label])

        self.fig_bot.canvas.draw_idle()

        # -------------------------
        #  PORUKA O ISHODU (jedan msg)
        # -------------------------
        sett_n = len(result.get("settlements", []))
        city_n = len(result.get("cities", []))
        dev_vp = int(result.get("dev_vp", 0))
        army_vp = int(result.get("army_vp", 0))
        sett_vp = sett_n * 1
        city_vp = city_n * 2
        total_vp = sett_vp + city_vp + dev_vp + army_vp

        built = result.get("built_counts", {"road": 0, "settlement": 0, "city": 0})
        msg = [
            f'Target wining points: {target_vp} WP',
            f'Total rollings to the goal: {result.get("rolls_used", 0)}',
            f'Built: roads={built.get("road",0)}, settlements={built.get("settlement",0)}, cities={built.get("city",0)}',
        ]

        # VP breakdown to odmah ispod
        vp_lines = [
            f'\nWP categories:',
            f'  settlements: {sett_n} × 1 = {sett_vp}',
            f'  cities: {city_n} × 2 = {city_vp}',
        ]
        if dev_vp > 0:
            vp_lines.append(f'  dev cards (WP): {dev_vp}')
        if army_vp > 0:
            vp_lines.append(f'  Largest Army (Knight): {army_vp}')
        vp_lines.append(f'  Total: {total_vp} WP')
        msg.extend(vp_lines)

        # --- POČETNE POZICIJE ---
        start_vs = list(result.get("start_settlements", []))
        if start_vs:
            start_lines = []
            for vkey in start_vs:
                px, py = self._vertex_pixel_from_key(vkey)
                start_lines.append(f"({px:.2f},{py:.2f})")
            msg.append("\nStarting settlements (positins): " + ", ".join(start_lines))

        # --- DEV KARTE (ukupno = u ruci + odigrano) ---
        dev_hand = result.get("dev_hand", {})
        try:
            DEV_KNIGHT = catan_engine.DEV_KNIGHT
            DEV_RB     = catan_engine.DEV_RB
            DEV_YOP    = catan_engine.DEV_YOP
            DEV_VP     = catan_engine.DEV_VP
        except Exception:
            DEV_KNIGHT, DEV_RB, DEV_YOP, DEV_VP = "KNIGHT","ROAD_BUILDING","YOP","VP"

        def _count_in_hand(d, *keys):
            for k in keys:
                if k in d: return int(d[k])
                if isinstance(k, str):
                    if k.upper() in d: return int(d[k.upper()])
                    if k.lower() in d: return int(d[k.lower()])
                    cap = k[:1].upper()+k[1:].lower()
                    if cap in d: return int(d[cap])
            return 0

        kn_in_hand  = _count_in_hand(dev_hand, DEV_KNIGHT, "knight")
        rb_in_hand  = _count_in_hand(dev_hand, DEV_RB, "road_building", "rb")
        yop_in_hand = _count_in_hand(dev_hand, DEV_YOP, "yop", "year_of_plenty", "year of plenty")
        vp_in_hand  = _count_in_hand(dev_hand, DEV_VP, "vp", "victory_point")

        kn_played   = int(result.get("knights_played", 0))
        rb_played   = int(result.get("rb_played", 0))
        yop_played  = int(result.get("yop_played", 0))

        msg.append("\nDEV cards:")
        msg.append(f"  Knight: total {kn_in_hand + kn_played}  (in hand {kn_in_hand}, played {kn_played})")
        msg.append(f"  Road Building: total {rb_in_hand + rb_played}  (in hand {rb_in_hand}, played {rb_played})")
        msg.append(f"  Year of Plenty: total {yop_in_hand + yop_played}  (in hand {yop_in_hand}, played {yop_played})")
        if vp_in_hand:
            msg.append(f"  WP cards (in hand): {vp_in_hand}")
            
        gained = result.get("resource_gained", {})
        spent  = result.get("resource_spent", {})
        stolen = result.get("resource_stolen", {})

        def _fmt_counter(d, order=('Wood','Brick','Sheep','Wheat','Stone')):
            parts = []
            for k in order:
                if k in d:
                    parts.append(f"{k}={int(d[k])}")
            # ako ima nešto van standardnih 5, prikaži i to
            for k, v in d.items():
                if k not in order:
                    parts.append(f"{k}={int(v)}")
            return ", ".join(parts) if parts else "—"
        
        # --- TRADES (Give / Get) ---
        tr_give = result.get("trades_give", {})
        tr_get  = result.get("trades_get", {})
        tg = Counter(result.get("trades_give", {}))
        tget = Counter(result.get("trades_get", {}))
        tc = result.get("trade_counts", {})

        def _fmt_counter(d, order=('Wood','Brick','Sheep','Wheat','Stone')):
            parts = []
            for k in order:
                if k in d:
                    parts.append(f"{k}={int(d[k])}")
            for k, v in d.items():
                if k not in order:
                    parts.append(f"{k}={int(v)}")
            return ", ".join(parts) if parts else "—"

        msg.append("\nTrades:")
        msg.append("  Give: " + _fmt_counter(tr_give))
        msg.append("  Get:  " + _fmt_counter(tr_get))
        msg.append(f"Total give: {sum(tg.values())}, total get: {sum(tget.values())}")
        
        msg.append("\nTrade sources:")
        msg.append(f"  Bank 4:1: {int(tc.get('bank', 0))} tradeova")
        msg.append(f"  Harbor 3:1: {int(tc.get('harbor_3to1', 0))} tradeova")
        msg.append(f"  Resource-harbor 2:1: {int(tc.get('harbor_2to1', 0))} tradeova")
        msg.append(f"  Swap 1:1: {tc.get('swap', 0)} tradeova")

        msg.append("\nResource:")
        msg.append("  Gained: " + _fmt_counter(gained))
        msg.append("  Spent: " + _fmt_counter(spent))
        msg.append("Stolen/dropped at 7: " + _fmt_counter(stolen))
        
        sb = result.get("spent_breakdown", {})  # dict({'road': {...}, 'settlement': {...}, 'city': {...}, 'dev': {...}})
        def _fmt_all(d):
            if not d: return "—"
            order = ('Wood','Brick','Sheep','Wheat','Stone')
            parts = [f"{k}={d.get(k,0)}" for k in order if d.get(k,0)]
            # prikaži i sve ostale ključeve koji nisu u order
            parts += [f"{k}={v}" for k, v in d.items() if k not in order and v]
            return ", ".join(parts) if parts else "—"

        msg.append("\nSpent by action:")
        msg.append("  Roads: " + _fmt_all(sb.get('road', {})))
        msg.append("  Settlements:  " + _fmt_all(sb.get('settlement', {})))
        msg.append("  Cities: " + _fmt_all(sb.get('city', {})))
        msg.append("  DEV:   " + _fmt_all(sb.get('dev', {})))
        

        # --- BACANJA PO BROJEVIMA (s resursima na tim brojevima) ---
        num_to_res = defaultdict(set)
        for h in self.current_map:
            num = getattr(h, "number", None)
            res = getattr(h, "resource", None)
            if num is None or res in (None, "Desert"):
                continue
            num_to_res[num].add(res)

        dice_h = result.get("dice_hist", {})
        def _get_count(s):
            return int(dice_h.get(s, dice_h.get(str(s), 0)))

        order_res = ('Wood','Brick','Sheep','Wheat','Stone')
        lines = []
        for s in range(2, 13):
            res_list = sorted(list(num_to_res.get(s, set())),
                            key=lambda r: order_res.index(r) if r in order_res else 999)
            res_txt = ", ".join(res_list) if res_list else "—"
            lines.append(f"{s} ({res_txt}) — {_get_count(s)} times")
        msg.append("\nRollings by numbers :\n" + "\n".join(lines))

        # PRIKAŽI
        mbox.showinfo("Bot-game — result", "\n".join(msg))
        self._show_dice_histogram(result["dice_hist"],
                          total_rolls=result.get("rolls_used", 0),
                          title="Bot-game — histogram",
                          reuse_key="bot")


    def _ui_pick_robber_hex(self, allowed_hexes, state):
        """
        Modalni listbox: korisnik bira heks za lopova.
        allowed_hexes: lista models.Hexagon (već filtrirano u engine-u)
        state: npr. {"roll_index": ..., "seven_index": ...} (ne koristi se ali može za naslov)
        """
        import tkinter as tk
        from tkinter import ttk

        if not allowed_hexes:
            return None

        dlg = tk.Toplevel(self)
        dlg.title(f"Choose hexe for Knight (7 #{state.get('seven_index','?')})")
        dlg.transient(self)
        dlg.grab_set()

        ttk.Label(dlg, text="Allowed hexes (resource, number, q,r):").pack(padx=10, pady=(10,4), anchor="w")

        lb = tk.Listbox(dlg, height=min(10, len(allowed_hexes)), width=38)
        lb.pack(padx=10, pady=4, fill="both", expand=True)

        items = []
        for h in allowed_hexes:
            q, r, s = getattr(h, "coords", (0,0,0))
            res = getattr(h, "resource", "?")
            num = getattr(h, "number", None)
            txt = f"{res:8s}  {str(num) if num is not None else '-':>2}  @ ({q},{r})"
            items.append((txt, h))
            lb.insert("end", txt)

        chosen = {"hex": None}

        def _ok(*_):
            sel = lb.curselection()
            if sel:
                chosen["hex"] = items[sel[0]][1]
            dlg.destroy()

        def _cancel(*_):
            dlg.destroy()

        btns = ttk.Frame(dlg)
        btns.pack(padx=10, pady=(6,10), fill="x")
        ttk.Button(btns, text="U redu", command=_ok).pack(side="right", padx=5)
        ttk.Button(btns, text="Odustani", command=_cancel).pack(side="right")

        lb.bind("<Double-1>", _ok)
        dlg.bind("<Return>", _ok)
        dlg.bind("<Escape>", _cancel)

        # centriraj malo
        dlg.update_idletasks()
        dlg.geometry(f"+{self.winfo_rootx()+50}+{self.winfo_rooty()+50}")

        self.wait_window(dlg)
        return chosen["hex"] or None

    def _show_dice_histogram(
        self,
        dice_hist: dict,
        trials: int = None,
        rolls_per_trial: int = None,
        *,
        total_rolls: int = None,
        title: str = "Histogram of rollings (2-12)",
        reuse_key: str = "hist",        # npr. "sim" ili "bot"
    ):
        """Prikaži bar-chart 2..12. Možeš dati trials+rolls_per_trial ili total_rolls."""
        # -- riješi total --
        if total_rolls is None:
            if trials is not None and rolls_per_trial is not None:
                total_rolls = trials * rolls_per_trial
            else:
                # fallback: zbroji histogram
                total_rolls = sum(int(dice_hist.get(i, dice_hist.get(str(i), 0))) for i in range(2, 13))

        # -- jedan prozor po kontekstu (sim/bot) --
        if not hasattr(self, "_hist_windows"):
            self._hist_windows = {}
        old = self._hist_windows.get(reuse_key)
        if old and old.winfo_exists():
            try:
                old.destroy()
            except Exception:
                pass

        top = tk.Toplevel(self)
        top.title(title)
        top.resizable(True, True)
        self._hist_windows[reuse_key] = top
        top.protocol("WM_DELETE_WINDOW", lambda: (self._hist_windows.pop(reuse_key, None), top.destroy()))

        # -- Figure + chart --
        fig = Figure(figsize=(7.6, 4.6), dpi=100)
        ax = fig.add_subplot(111)

        xs = list(range(2, 13))
        # ključevi mogu biti int ili str
        ys = [int(dice_hist.get(x, dice_hist.get(str(x), 0))) for x in xs]

        ax.bar(xs, ys)
        ax.set_xticks(xs)
        ax.set_xlabel("Sum on dices")
        ax.set_ylabel("Frequency")

        subtitle = (f"{trials} × {rolls_per_trial} = {total_rolls} rollings"
                    if trials is not None and rolls_per_trial is not None
                    else f"Total rollings: {total_rolls}")
        ax.set_title(f"{title}\n{subtitle}")

        # brojevi iznad stupaca
        for x, y in zip(xs, ys):
            ax.text(x, y, str(y), ha='center', va='bottom', fontsize=9)

        canvas = FigureCanvasTkAgg(fig, master=top)
        canvas.get_tk_widget().pack(fill="both", expand=True)
        canvas.draw()
        
        def _close_hist():
            self._hist_windows.pop(reuse_key, None)
            top.destroy()
            
        btn_bar = ttk.Frame(top)
        btn_bar.pack(fill="x", padx=8, pady=(0, 10))
        ttk.Button(btn_bar, text="Close", command=_close_hist).pack(side="right")

    def _show_best4_realized_curves(self, sim):
        """
        Linijski graf: kumulativni prinosi po bacanjima.
        Za svakog igrača dvije krivulje: selo1 (puna linija), selo2 (isprekidana).
        """
        # jedan prozor po kontekstu
        if not hasattr(self, "_best4_windows"):
            self._best4_windows = {}
        old = self._best4_windows.get("curves")
        if old and old.winfo_exists():
            try: old.destroy()
            except Exception: pass

        top = tk.Toplevel(self)
        top.title("Simulated Yields — Curves (4 Players)")
        top.geometry("820x520")
        self._best4_windows["curves"] = top
        top.protocol("WM_DELETE_WINDOW", lambda: (self._best4_windows.pop("curves", None), top.destroy()))

        fig = Figure(figsize=(7.8, 4.8), dpi=100)
        ax = fig.add_subplot(111)

        # boje: “bijeli” igrač neka bude crna linija da bude vidljiv na bijeloj pozadini
        color_for_pid = {0: 'black', 1: 'dodgerblue', 2: 'orange', 3: 'crimson'}

        for curve in sim["curves"]:
            pid = curve["player"]
            xs = curve["xs"]
            y1 = curve["y1"]
            y2 = curve["y2"]
            col = color_for_pid.get(pid, 'gray')
            ax.plot(xs, y1, color=col, linewidth=2.0, label=f"Player {pid+1} — settlement 1")
            ax.plot(xs, y2, color=col, linewidth=2.0, linestyle='--', label=f"Player {pid+1} — settlement 2")

        ax.set_xlabel("Rollings")
        ax.set_ylabel("Total Resources Collected")
        ax.set_title(f"Simulated Yield Curves (total rollings: {sim['total_rolls']})")
        ax.legend(ncol=2, fontsize=9)

        canvas = FigureCanvasTkAgg(fig, master=top)
        canvas.get_tk_widget().pack(fill="both", expand=True, padx=8, pady=8)
        canvas.draw()

        bar = ttk.Frame(top)
        bar.pack(fill="x", padx=8, pady=(0, 10))
        ttk.Button(bar, text="Close", command=lambda: (self._best4_windows.pop("curves", None), top.destroy())).pack(side="right")


    def _show_best4_totals(self, sim):
        """
        Bar-chart: ukupno prva sela vs druga sela + prosjek po bacanju.
        """
        if not hasattr(self, "_best4_windows"):
            self._best4_windows = {}
        old = self._best4_windows.get("totals")
        if old and old.winfo_exists():
            try: old.destroy()
            except Exception: pass

        top = tk.Toplevel(self)
        top.title("Total Yield — First vs Second Settlements")
        top.geometry("560x420")
        self._best4_windows["totals"] = top
        top.protocol("WM_DELETE_WINDOW", lambda: (self._best4_windows.pop("totals", None), top.destroy()))

        fig = Figure(figsize=(5.4, 3.6), dpi=100)
        ax = fig.add_subplot(111)

        first = int(sim["total_first"])
        second = int(sim["total_second"])
        ax.bar([0, 1], [first, second])
        ax.set_xticks([0, 1])
        ax.set_xticklabels(["First settlements (sum of 4 players)", "Second settlements (sum of 4 players)"], rotation=0)
        ax.set_ylabel("Total resources")
        ax.set_title("Total realized yield (all 4 players)")

        # brojevi iznad stupaca
        for x, y in zip([0, 1], [first, second]):
            ax.text(x, y, str(y), ha='center', va='bottom', fontsize=10)

        canvas = FigureCanvasTkAgg(fig, master=top)
        canvas.get_tk_widget().pack(fill="both", expand=True, padx=8, pady=(8, 0))
        canvas.draw()

        # prosjek po bacanju, skalarno po jednom selu (zbroj/4)
        avg1 = sim["avg_first_per_roll"]
        avg2 = sim["avg_second_per_roll"]
        info = ttk.Label(
            top,
            text=(
                f"Average gainings of the first settlements per roll (per settlement): {avg1:.3f}\n"
                f"Average gainings of the second settlements per roll (per settlement): {avg2:.3f}"
            ),
            justify="center"
        )
        info.pack(fill="x", padx=8, pady=8)

        bar = ttk.Frame(top)
        bar.pack(fill="x", padx=8, pady=(0, 10))
        ttk.Button(bar, text="Close", command=lambda: (self._best4_windows.pop("totals", None), top.destroy())).pack(side="right")


    def _vertex_pixel_from_key(self, vertex_key):
        xs, ys = [], []
        for (q, r, s) in vertex_key:
            x, y = map_generate.cube_to_flat_top_pixel(q, r)
            xs.append(x); ys.append(y)
        return float(np.mean(xs)), float(np.mean(ys))
