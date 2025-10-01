# Catan Board Game Simulator

This project is a Python implementation of **Settlers of Catan** mechanics with an interactive GUI built using **Tkinter** and **Matplotlib**.  
It combines **map generation**, **simulation of resource yields**, and a **bot player** capable of playing towards a victory point goal.

---

## ✨ Features

- **Balanced Map Generator**  
  - Randomly generates hex tiles with resources, respecting Catan rules (e.g., max cluster size ≤ 3).  
  - Assigns number tokens so that “6” and “8” are never adjacent, and special constraints like avoiding 2 next to 12.  
  - Places harbors around the board following official spacing rules.

- **Interactive GUI**  
  - Main menu with three modes:
    1. **Map Generation** – visualize a valid Catan board with resources, numbers, and harbors.  
    2. **Game Simulation** – run dice roll simulations to analyze which starting spots yield the most resources.  
    3. **Bot Player** – let the bot play a full game towards a configurable victory point target.

- **Simulation Tools**  
  - Calculate and highlight the **best settlement locations** for a given number of dice rolls.  
  - Compare **top 5 settlement positions** across multiple simulations.  
  - Visualize **histograms of dice results** and resource yield curves over time.

- **Bot Gameplay**  
  - Automated player that:
    - Places initial settlements and roads following heuristics/simulation.  
    - Rolls dice, collects resources, builds roads/settlements/cities, and buys dev cards.  
    - Uses harbors for trades (4:1, 3:1, 2:1 depending on position).  
    - Plays knights, road building, and year of plenty cards strategically.  
  - Tracks statistics like resources gained/spent, trades, robber movements, and dev card usage.

---

## 🛠️ Technologies Used

- **Python 3**
- **Tkinter** (UI)
- **Matplotlib** (board rendering, charts)
- **Algorithms**: BFS, DFS, IDDFS, greedy heuristics, Monte Carlo simulations

---

## 🚀 How It Works

1. **Launch the App**  
   Run:
   ```bash
   python main.py
   ```
   This opens the main menu with all modes.

2. **Generate a Map**  
   - Creates a fresh Catan board with legal placement of resources, numbers, and harbors.  
   - Useful both for personal play and for printing a custom board setup.

3. **Run Simulations**  
   - Choose number of dice rolls and see which vertices (settlement spots) perform best.  
   - Top spots are marked directly on the board.

4. **Play with the Bot**  
   - Select a victory point target (default 10 VP).  
   - Watch as the bot builds roads, settlements, and cities automatically until it reaches the goal.  
   - Detailed statistics and histograms summarize the game.

In addition to map generation and simulations, the project also supports an **automatic placement of the best starting settlements for 4 players**:

- Placements follow the official Catan rules, especially the **distance rule** (no adjacent settlements).  
- Players are assigned starting spots based on **statistical probabilities** of resource yields.  
- The system then calculates how much each player’s settlements produced during the simulation, giving a clear overview of their potential advantage.


---

## 📂 Project Structure

- `models.py` – Data models (Hexagon, Vertex, Harbor)  
- `map_generate.py` – Resource and number assignment logic for hexes  
- `harbors.py` – Rules and algorithms for harbor placement  
- `catan_engine.py` – Core game logic (graph construction, simulations, bot AI)  
- `app_ui.py` – Tkinter UI and Matplotlib visualization  
- `app.py` – Entry point  

---

## 🔮 Future Work

- Extend the bot with stronger AI (e.g., machine learning).  
- Add multiplayer support with human vs. bot games.  
- Implement more advanced trade strategies.  

---

## 📸 Screenshots

You can check out some screenshots of the program in action inside the "screenshots" folder.

---
