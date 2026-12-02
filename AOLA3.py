import sys
import os
import serial
import serial.tools.list_ports
import threading
import time
from datetime import datetime
import customtkinter as ctk
from tkinter import messagebox, filedialog
import queue

# Libreria per la gestione avanzata dei fogli Excel multipli
import pandas as pd

ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")

class LaserCollectorApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("AOLA - Arduino Oscilloscope Laser Analyser v1.4")
        self.geometry("1300x800") 
        self.configure(fg_color="#0f1115")

        self.serial_port = None
        self.is_connected = False
        self.is_verifying = False
        self.is_recording = False
        self.selected_file_path = ""
        self.current_session_data = [] 
        self.plot_data = [0] * 1000 
        
        self.data_queue = queue.Queue()
        
        self.dev_mode = False
        self.password_segreta = "AOLA2026" 

        self.gain_map = {
            "2/3x (+/- 6.144V)": (0, 0.1875),
            "1x (+/- 4.096V)": (1, 0.125),
            "2x (+/- 2.048V)": (2, 0.0625),
            "4x (+/- 1.024V)": (3, 0.03125),
            "8x (+/- 0.512V)": (4, 0.015625),
            "16x (+/- 0.256V)": (5, 0.0078125)
        }
        
        self.durata_map = {
            "10s": 10000,
            "30s": 30000,
            "1 min": 60000,
            "2 min": 120000,
            "5 min": 300000,
            "10 min": 600000
        }
        
        self.p_val = ctk.StringVar(value="27")
        self.m_val = ctk.StringVar(value="500") 
        self.e_val = ctk.StringVar(value="2500") 
        self.d_val = ctk.StringVar(value="4000") 
        self.gain_val = ctk.StringVar(value="1x (+/- 4.096V)")
        
        self.f_val = ctk.StringVar(value="860")
        self.durata_val = ctk.StringVar(value="30s")

        self._setup_gui()
        
        self.after(100, self.process_queue_data)
        self.after(130, self.update_plot)

    def _setup_gui(self):
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # --- SIDEBAR ---
        self.sidebar = ctk.CTkFrame(self, width=280, corner_radius=0, fg_color="#16191e", border_width=1, border_color="#1f2329")
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        ctk.CTkLabel(self.sidebar, text="LASER_COLLECTOR", font=("Courier", 20, "bold"), text_color="#3b82f6").pack(pady=(20, 10))

        f_port = ctk.CTkFrame(self.sidebar, fg_color="transparent"); f_port.pack(fill="x", padx=20)
        ctk.CTkLabel(f_port, text="SERIAL_PORT", font=("Courier", 10, "bold"), text_color="#888").pack(side="left")
        ctk.CTkButton(f_port, text="↺", width=30, height=20, command=self.refresh_ports).pack(side="right")
        
        self.port_menu = ctk.CTkOptionMenu(self.sidebar, values=self._get_ports(), fg_color="#1a1e24")
        self.port_menu.pack(pady=(5, 10), padx=20, fill="x")
        
        self.conn_btn = ctk.CTkButton(self.sidebar, text="CONNECT_SYSTEM", command=self.toggle_connection, border_width=1)
        self.conn_btn.pack(pady=5, padx=20, fill="x")

        self.status_label = ctk.CTkLabel(self.sidebar, text="DISCONNESSO", font=("Courier", 10, "bold"), text_color="#ef4444")
        self.status_label.pack(pady=2)

        self.aiming_frame = ctk.CTkFrame(self.sidebar, fg_color="#1a1e24", border_width=1, border_color="#1f2329")
        self.aiming_frame.pack(fill="x", padx=20, pady=5)
        ctk.CTkLabel(self.aiming_frame, text="CONTROLLO LASER / MIRA", font=("Courier", 11, "bold"), text_color="#3b82f6").pack(pady=5)
        
        aiming_input_f = ctk.CTkFrame(self.aiming_frame, fg_color="transparent")
        aiming_input_f.pack(fill="x", padx=10)
        
        self.aiming_entry = ctk.CTkEntry(aiming_input_f, width=60, font=("Courier", 11), state="disabled")
        self.aiming_entry.pack(side="left", padx=(10, 0))
        self.aiming_entry.insert(0, "0")
        self.aiming_entry.bind("<Return>", lambda e: self.on_aiming_input_change("entry"))
        
        ctk.CTkLabel(aiming_input_f, text="%", font=("Courier", 10)).pack(side="left", padx=5)
        
        self.aiming_slider = ctk.CTkSlider(self.aiming_frame, from_=0, to=100, number_of_steps=100, command=lambda v: self.on_aiming_input_change("slider", v), state="disabled")
        self.aiming_slider.set(0)
        self.aiming_slider.pack(padx=10, pady=5)
        
        self.laser_off_btn = ctk.CTkButton(self.aiming_frame, text="LASER OFF", fg_color="#ef4444", hover_color="#991b1b", height=24, command=self.turn_laser_off, state="disabled")
        self.laser_off_btn.pack(pady=(0, 5), padx=10, fill="x")

        params_frame = ctk.CTkFrame(self.sidebar, fg_color="transparent"); params_frame.pack(fill="x", padx=20, pady=5)
        self._create_input(params_frame, "POWER (%)", self.p_val)
        self._create_input(params_frame, "TIME_ON (ms)", self.m_val)
        self._create_input(params_frame, "TIME_OFF (ms)", self.e_val)
        self._create_input(params_frame, "INIT_DELAY (ms)", self.d_val)
        
        self.gain_menu = ctk.CTkOptionMenu(params_frame, values=list(self.gain_map.keys()), variable=self.gain_val, fg_color="#1a1e24")
        self.gain_menu.pack(fill="x", pady=(5, 0))

        f_dur = ctk.CTkFrame(params_frame, fg_color="transparent"); f_dur.pack(fill="x", pady=(5, 0))
        self.durata_lbl = ctk.CTkLabel(f_dur, text="DURATA ANALISI", font=("Courier", 10), text_color="#888")
        self.durata_lbl.pack(side="left")
        self.durata_menu = ctk.CTkOptionMenu(f_dur, values=list(self.durata_map.keys()), variable=self.durata_val, fg_color="#1a1e24", width=100, command=self.on_durata_changed)
        self.durata_menu.pack(side="right")

        f_freq = ctk.CTkFrame(params_frame, fg_color="transparent"); f_freq.pack(fill="x", pady=(5, 0))
        ctk.CTkLabel(f_freq, text="FREQ (SPS)", font=("Courier", 10), text_color="#888").pack(side="left")
        self.rate_menu = ctk.CTkOptionMenu(f_freq, values=["860", "475", "250", "128", "64", "32", "16", "8"], variable=self.f_val, fg_color="#1a1e24", width=100)
        self.rate_menu.pack(side="right")

        self.sync_btn = ctk.CTkButton(self.sidebar, text="SYNC_PARAMETERS", command=self.sync_params, state="disabled")
        self.sync_btn.pack(pady=10, padx=20, fill="x")

        # --- TERMINALE INIEZIONE COMANDI (Sbloccato in Dev Mode) ---
        self.terminal_frame = ctk.CTkFrame(self.sidebar, fg_color="#111317", border_width=1, border_color="#d08770")
        self.terminal_entry = ctk.CTkEntry(self.terminal_frame, placeholder_text="Invia comando seriale...", font=("Courier", 10))
        self.terminal_entry.pack(side="left", fill="x", expand=True, padx=5, pady=5)
        self.terminal_entry.bind("<Return>", self.send_custom_serial_cmd)

        self.dev_btn = ctk.CTkButton(self.sidebar, text="DEV MODE (INATTIVA)", height=35, font=("Courier", 11, "bold"), fg_color="#2e3440", text_color="#d8dee9", border_width=1, border_color="#4c566a", command=self.toggle_developer_mode)
        self.dev_btn.pack(side="bottom", pady=15, padx=20, fill="x")

        # --- MAIN AREA ---
        main_container = ctk.CTkFrame(self, fg_color="transparent")
        main_container.grid(row=0, column=1, sticky="nsew", padx=20, pady=(20, 20))

        # Monitor Grafico
        monitor_frame = ctk.CTkFrame(main_container, fg_color="#0a0c10", border_width=1, border_color="#1f2329")
        monitor_frame.pack(fill="both", expand=True, padx=10, pady=5)
        self.canvas = ctk.CTkCanvas(monitor_frame, bg="#0a0c10", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True, padx=20, pady=10)

        # File path selection
        file_frame = ctk.CTkFrame(main_container, fg_color="transparent"); file_frame.pack(fill="x", padx=10, pady=5)
        self.path_entry = ctk.CTkEntry(file_frame, placeholder_text="Scegli percorso... (.xlsx per salvare più fogli numerati)", font=("Courier", 11))
        self.path_entry.pack(side="left", fill="x", expand=True, padx=(0, 10))
        self.path_entry.bind("<KeyRelease>", lambda e: self._update_button_states_by_path())
        ctk.CTkButton(file_frame, text="SFOGLIA", width=80, command=self.browse_file).pack(side="right")

        # Pulsanti operativi principali
        btn_frame = ctk.CTkFrame(main_container, fg_color="transparent"); btn_frame.pack(fill="x", padx=10, pady=5)
        self.start_btn = ctk.CTkButton(btn_frame, text="START LIVE STREAM", command=self.start_acquisition, state="disabled", height=45, fg_color="#3b82f6", font=("Courier", 13, "bold"))
        self.start_btn.pack(side="left", fill="x", expand=True, padx=(0, 10))
        self.stop_btn = ctk.CTkButton(btn_frame, text="ABORT / STOP", command=self.abort_measurement, state="disabled", height=45, fg_color="#ef4444", font=("Courier", 13, "bold"))
        self.stop_btn.pack(side="right", fill="x", expand=True)

    def _create_input(self, parent, label, var):
        f = ctk.CTkFrame(parent, fg_color="transparent"); f.pack(fill="x", pady=2)
        ctk.CTkLabel(f, text=label, font=("Courier", 10), text_color="#555").pack(side="left")
        ctk.CTkEntry(f, textvariable=var, width=70, font=("Courier", 11)).pack(side="right")

    def _get_ports(self):
        return [p.device for p in serial.tools.list_ports.comports()] or ["Nessuna porta"]

    def refresh_ports(self):
        ports = self._get_ports()
        self.port_menu.configure(values=ports)
        if ports: self.port_menu.set(ports[0])

    def on_durata_changed(self, choice):
        all_rates = ["860", "475", "250", "128", "64", "32", "16", "8"]
        if self.dev_mode:
            self.rate_menu.configure(values=all_rates)
            return

        if choice in ["10s", "30s", "1 min"]:
            allowed_rates = all_rates
        elif choice == "2 min":
            allowed_rates = ["475", "250", "128", "64", "32", "16", "8"]
        elif choice == "5 min":
            allowed_rates = ["250", "128", "64", "32", "16", "8"]
        elif choice == "10 min":
            allowed_rates = ["128", "64", "32", "16", "8"]
        else:
            allowed_rates = ["128", "64", "32", "16", "8"]

        self.rate_menu.configure(values=allowed_rates)
        if self.f_val.get() not in allowed_rates:
            self.f_val.set(allowed_rates[0])

    def _update_button_states_by_path(self):
        if not self.is_connected:
            return
        path = self.path_entry.get().strip()
        if not path:
            self.start_btn.configure(text="START LIVE STREAM", fg_color="#3b82f6", state="normal")
        else:
            self.start_btn.configure(text="START_ACQUISITION", fg_color="#22c55e", state="normal")

    def toggle_developer_mode(self):
        if not self.dev_mode:
            dialog = ctk.CTkInputDialog(text="Inserisci codice sblocco sviluppatore:", title="Dev Mode")
            pw = dialog.get_input()
            if pw == self.password_segreta:
                self.dev_mode = True
                self.dev_btn.configure(text="⚙ DEV MODE [ATTIVA]", fg_color="#ebcb4b", text_color="#2e3440", border_color="#d08770")
                if self.is_connected:
                    self.status_label.configure(text="MODALITÀ SVILUPPATORE ATTIVA", text_color="#f59e0b")
                self.on_durata_changed(self.durata_val.get())
                
                self.terminal_frame.pack(pady=5, padx=20, fill="x", before=self.dev_btn)
                messagebox.showinfo("Sblocco", "Modalità sviluppatore attiva:\n- Terminale comandi pronto\n- Limiti hardware di campionamento disattivati.")
            elif pw is not None:
                messagebox.showerror("Errore", "Codice non corretto.")
        else:
            self.dev_mode = False
            self.dev_btn.configure(text="ATTIVA SVILUPPATORE (DEV)", fg_color="#2e3440", text_color="#d8dee9", border_color="#4c566a")
            if self.is_connected:
                self.status_label.configure(text="CONNESSO E PRONTO", text_color="#22c55e")
            self.on_durata_changed(self.durata_val.get())
            
            self.terminal_frame.pack_forget()
            messagebox.showinfo("Blocco", "Modalità standard ripristinata.")

    def send_custom_serial_cmd(self, event=None):
        cmd = self.terminal_entry.get().strip()
        if cmd and self.serial_port and self.serial_port.is_open:
            if not cmd.endswith('\n'):
                cmd += '\n'
            self.serial_port.write(cmd.encode())
            self.terminal_entry.delete(0, "end")

    def browse_file(self):
        path = filedialog.asksaveasfilename(defaultextension=".xlsx", 
                                            filetypes=[("Excel moderno", "*.xlsx"), ("CSV", "*.csv"), ("Testo", "*.txt")])
        if path:
            self.selected_file_path = path
            self.path_entry.delete(0, "end"); self.path_entry.insert(0, path)
            self._update_button_states_by_path()

    def toggle_connection(self):
        if not self.is_connected:
            try:
                port = self.port_menu.get()
                if port == "Nessuna porta": return
                
                self.serial_port = serial.Serial(port, 1000000, timeout=0.1)
                self.is_verifying = True
                self.status_label.configure(text="ATTESA BOOT (2s)...", text_color="#f59e0b")
                
                threading.Thread(target=self.read_serial_loop, daemon=True).start()
                self.after(2000, self._send_handshake)
                self.after(4000, self._check_handshake_timeout)
                
            except Exception as e: 
                messagebox.showerror("Errore Connessione", str(e))
                self.is_verifying = False
                self.status_label.configure(text="ERRORE", text_color="#ef4444")
        else:
            self._disconnect()

    def _send_handshake(self):
        if self.is_verifying and self.serial_port:
            try:
                self.serial_port.reset_input_buffer()
                self.status_label.configure(text="VERIFICA IN CORSO...", text_color="#f59e0b")
                self.serial_port.write(b'V\n')
            except: pass

    def _check_handshake_timeout(self):
        if self.is_verifying:
            self.is_verifying = False
            self._disconnect()
            messagebox.showerror("Errore", "Il sistema non risponde (Handshake fallito).\nVerifica la porta e il firmware.")

    def _disconnect(self):
        self.is_connected = False
        self.is_verifying = False
        if self.serial_port: 
            try: self.serial_port.close()
            except: pass
        self.conn_btn.configure(text="CONNECT_SYSTEM", fg_color="#3b82f6")
        self.status_label.configure(text="DISCONNESSO", text_color="#ef4444")
        self.sync_btn.configure(state="disabled")
        self.start_btn.configure(state="disabled")
        self.aiming_slider.configure(state="disabled")
        self.aiming_entry.configure(state="disabled")
        self.laser_off_btn.configure(state="disabled")
        self.terminal_frame.pack_forget()

    def sync_params(self, silent=False):
        if self.serial_port and (self.is_connected or self.dev_mode):
            try:
                try:
                    p_power = int(self.p_val.get())
                    if p_power > 50 and not silent:
                        scelta = messagebox.askyesno("⚠️ ATTENZIONE SICUREZZA", f"Hai impostato una potenza laser del {p_power}% (>50%).\nVuoi procedere comunque e confermare la sincronizzazione?")
                        if not scelta:
                            self.p_val.set("27")
                            return False
                except ValueError: pass

                g_idx = self.gain_map[self.gain_val.get()][0]
                
                path = self.path_entry.get().strip()
                durata_ms = 7200000 if not path else self.durata_map[self.durata_val.get()]
                
                cmd = f"p{self.p_val.get()} m{self.m_val.get()} e{self.e_val.get()} d{self.d_val.get()} g{g_idx} f{self.f_val.get()} t{durata_ms}\n"
                self.serial_port.write(cmd.encode())
                if not silent: 
                    color = "#f59e0b" if self.dev_mode else "#22c55e"
                    txt = "PARAMETRI SYNC (DEV)" if self.dev_mode else "PARAMETRI SINCRONIZZATI"
                    self.status_label.configure(text=txt, text_color=color)
                return True
            except Exception as e:
                if not silent: messagebox.showerror("Errore Sync", str(e))
                return False
        return False

    def on_aiming_input_change(self, source, value=None):
        if not (self.serial_port and self.is_connected): return
        try:
            if source == "slider":
                val = int(value)
            else:
                val = self.aiming_entry.get()
                if not val: val = 0
                val = int(val)
                val = max(0, min(100, val))

            if val > 50 and not self.dev_mode:
                scelta = messagebox.askyesno("⚠️ SOGLIA CRITICA LASER", f"Stai impostando la potenza di mira al {val}%.\nSuperiore alla soglia di sicurezza (50%).\n\nVuoi attivare questa potenza?")
                if not scelta:
                    self.turn_laser_off()
                    return

            self.aiming_slider.set(val)
            self.aiming_entry.delete(0, "end")
            self.aiming_entry.insert(0, str(val))
            
            pwm_val = int((val / 100) * 255)
            self.serial_port.write(f"L{pwm_val}\n".encode())
        except ValueError: pass

    def turn_laser_off(self):
        self.aiming_slider.set(0)
        self.aiming_entry.delete(0, "end")
        self.aiming_entry.insert(0, "0")
        if self.serial_port and self.is_connected:
            try: self.serial_port.write(b"L0\n")
            except: pass

    def start_acquisition(self):
        if not self.serial_port:
            messagebox.showerror("Errore", "Sistema non connesso serialmente.")
            return

        self.selected_file_path = self.path_entry.get().strip()
        
        if not self.sync_params(silent=True):
            return
            
        time.sleep(0.05) 
        self.current_session_data = [] 
        self.plot_data = [0] * 1000 
        
        if self.selected_file_path:
            # Se è un file di testo/csv scriviamo l'intestazione iniziale
            if not self.selected_file_path.lower().endswith('.xlsx'):
                try:
                    with open(self.selected_file_path, 'a', encoding='utf-8') as f:
                        now = datetime.now()
                        f.write(f"\n--- NUOVA SESSIONE AOLA ---\n")
                        f.write(f"GIORNO: {now.strftime('%A')}\nDATA: {now.strftime('%d/%m/%Y')} {now.strftime('%H:%M:%S')}\n")
                        f.write(f"PARAMETRI: P={self.p_val.get()}%, M={self.m_val.get()}ms, E={self.e_val.get()}ms, D={self.d_val.get()}ms, GAIN={self.gain_val.get()}, FREQ={self.f_val.get()}SPS\n")
                        f.write(f"Tempo_ms;Valore_RAW;Valore_mV\n")
                except Exception as e: 
                    messagebox.showerror("Errore File", f"Impossibile accedere al file di testo: {e}")
                    return

            txt_status = "ACQUISIZIONE IN CORSO"
            self.start_btn.configure(text="IN CORSO...")
        else:
            txt_status = "MONITORAGGIO LIVE ATTIVO"
            self.start_btn.configure(text="LIVE STREAMING...")

        self.is_recording = True
        self.status_label.configure(text=txt_status, text_color="#3b82f6" if not self.selected_file_path else "#22c55e")
        self.start_btn.configure(state="disabled")
        self.stop_btn.configure(state="normal")
        self.aiming_slider.configure(state="disabled"); self.aiming_entry.configure(state="disabled")
        self.laser_off_btn.configure(state="disabled")
        self.path_entry.configure(state="disabled")
        
        self.serial_port.write(b's\n') 

    def abort_measurement(self):
        if self.serial_port:
            self.serial_port.write(b'q\n') 
            was_live_stream = (not self.selected_file_path)
            self.is_recording = False
            self._reset_gui_after_analysis()
            
            if was_live_stream:
                self.status_label.configure(text="MONITORAGGIO LIVE TERMINATO", text_color="#3b82f6")
            else:
                self.status_label.configure(text="ANALISI INTERROTTA", text_color="#ef4444")
            self.current_session_data = []

    def read_serial_loop(self):
        while True:
            if self.serial_port and self.serial_port.is_open:
                try:
                    if self.serial_port.in_waiting:
                        line_bytes = self.serial_port.readline()
                        if not line_bytes: continue
                        line = line_bytes.decode(errors='ignore').strip()
                        if line:
                            self.data_queue.put(line)
                except Exception as e:
                    print(f"Serial Read Error: {e}")
            time.sleep(0.0005)

    def process_queue_data(self):
        try:
            h_gain = self.gain_map[self.gain_val.get()][1]
            
            for _ in range(100):
                if self.data_queue.empty():
                    break
                line = self.data_queue.get_nowait()
                
                if line == "READY" and self.is_verifying:
                    self.is_verifying = False
                    self.is_connected = True
                    self._on_handshake_success()
                elif "ERRORE_ADS_NON_TROVATO" in line:
                    messagebox.showwarning("Hardware Error", "ADS1115 non rilevato su bus I2C.\nControlla i collegamenti!")
                elif "--- DONE ---" in line: 
                    self._on_finished()
                elif "--- ABORTED ---" in line:
                    self._reset_gui_after_analysis()
                elif ";" in line:
                    parts = line.split(";")
                    if len(parts) >= 2:
                        t = parts[0]
                        try:
                            raw = int(parts[1])
                            mv = raw * h_gain
                            
                            self.plot_data.pop(0)
                            self.plot_data.append(mv)
                            
                            if self.is_recording:
                                self.current_session_data.append([int(t), raw, mv])
                        except ValueError:
                            pass 
        except Exception as e:
            pass
            
        self.after(5, self.process_queue_data)

    def _on_handshake_success(self):
        self.conn_btn.configure(text="DISCONNECT", fg_color="#ef4444")
        lbl_text = "DEV MODE ATTIVA" if self.dev_mode else "CONNESSO E PRONTO"
        lbl_color = "#f59e0b" if self.dev_mode else "#22c55e"
        self.status_label.configure(text=lbl_text, text_color=lbl_color)
        self._update_button_states_by_path()
        self.sync_btn.configure(state="normal")
        self.aiming_slider.configure(state="normal")
        self.aiming_entry.configure(state="normal")
        self.laser_off_btn.configure(state="normal")

    def _on_finished(self):
        if not self.is_recording: return
        self.is_recording = False
        self._reset_gui_after_analysis()

        if self.selected_file_path:
            scelta = messagebox.askyesno("Fine Analisi", "L'acquisizione è terminata con successo.\nVuoi procedere al salvataggio dei dati?")
            if scelta: 
                self.save_data_to_file()
            else: 
                self.status_label.configure(text="DATI ANNULLATI DALL'UTENTE", text_color="#f59e0b")
                self.current_session_data = [] 
        else:
            self.status_label.configure(text="MONITORAGGIO LIVE TERMINATO", text_color="#3b82f6")
            self.current_session_data = []

    def _reset_gui_after_analysis(self):
        self.start_btn.configure(state="normal")
        self.stop_btn.configure(state="disabled")
        self.aiming_slider.configure(state="normal"); self.aiming_entry.configure(state="normal")
        self.laser_off_btn.configure(state="normal")
        self.path_entry.configure(state="normal")
        self._update_button_states_by_path()

    def save_data_to_file(self):
        if not self.current_session_data:
            return

        ext = self.selected_file_path.split('.')[-1].lower() if '.' in self.selected_file_path else ''
        now = datetime.now()
        
        # --- CASO EXCEL (.xlsx) CON INTESTAZIONE E NUMERAZIONE PROGRESSIVA ---
        if ext == 'xlsx':
            try:
                # 1. Prepariamo i metadati di intestazione come righe di testo iniziali
                info_rows = [
                    ["--- NUOVA SESSIONE AOLA ---", ""],
                    ["GIORNO", now.strftime('%A')],
                    ["DATA / ORA", now.strftime('%d/%m/%Y %H:%M:%S')],
                    ["POTENZA LASER", f"{self.p_val.get()}%"],
                    ["TIME_ON", f"{self.m_val.get()} ms"],
                    ["TIME_OFF", f"{self.e_val.get()} ms"],
                    ["INIT_DELAY", f"{self.d_val.get()} ms"],
                    ["GUADAGNO ADS", self.gain_val.get()],
                    ["FREQ CAMPIONAMENTO", f"{self.f_val.get()} SPS"],
                    ["", ""],  # Riga vuota di stacco
                    ["Tempo_ms", "Valore_RAW", "Valore_mV"]  # Intestazioni delle colonne dati
                ]
                
                # 2. Uniamo metadati e dati effettivi in un unico dataframe di liste
                full_content = info_rows + self.current_session_data
                df_to_save = pd.DataFrame(full_content)
                
                # 3. Gestione della numerazione progressiva dei fogli
                sheet_number = 1
                if os.path.exists(self.selected_file_path):
                    try:
                        # Leggiamo la struttura esistente per capire quanti fogli ci sono
                        existing_sheets = pd.ExcelFile(self.selected_file_path).sheet_names
                        sheet_number = len(existing_sheets) + 1
                    except Exception:
                        pass
                
                sheet_name = f"Analisi_{sheet_number}"
                
                # 4. Scrittura effettiva tramite pandas ed openpyxl
                if os.path.exists(self.selected_file_path):
                    with pd.ExcelWriter(self.selected_file_path, mode='a', engine='openpyxl', if_sheet_exists='replace') as writer:
                        df_to_save.to_excel(writer, sheet_name=sheet_name, index=False, header=False)
                else:
                    with pd.ExcelWriter(self.selected_file_path, engine='openpyxl') as writer:
                        df_to_save.to_excel(writer, sheet_name=sheet_name, index=False, header=False)
                
                self.current_session_data = []
                self.status_label.configure(text=f"SALVATO SU {sheet_name}", text_color="#22c55e")
                messagebox.showinfo("Salvataggio", f"Dati aggiunti con successo nel foglio '{sheet_name}'!")
            except Exception as e:
                messagebox.showerror("Errore Scrittura Excel", f"Assicurati che il file Excel non sia aperto in un altro programma!\n\nDettaglio: {e}")
        
        # --- CASO STANDARD TESTO / CSV (In coda al file) ---
        else:
            try:
                with open(self.selected_file_path, 'a', encoding='utf-8') as f:
                    for row in self.current_session_data:
                        t, raw, mv = row
                        f.write(f"{t};{raw};{f'{mv:.4f}'.replace('.', ',')}\n")
                self.current_session_data = []
                self.status_label.configure(text="ANALISI SALVATA (TXT/CSV)", text_color="#22c55e")
                messagebox.showinfo("Salvataggio", "Dati salvati in coda al file correttamente.")
            except Exception as e:
                messagebox.showerror("Errore Scrittura", str(e))

    def update_plot(self):
        self.canvas.delete("all")
        w, h = self.canvas.winfo_width(), self.canvas.winfo_height()
        if w > 20:
            mid_y = h / 2
            
            if "2/3x" in self.gain_val.get(): max_mv = 6144
            elif "1x" in self.gain_val.get(): max_mv = 4096
            elif "2x" in self.gain_val.get(): max_mv = 2048
            elif "4x" in self.gain_val.get(): max_mv = 1024
            elif "8x" in self.gain_val.get(): max_mv = 512
            else: max_mv = 256
            
            scale_y = (h * 0.4) / max_mv 
            
            pts = []
            for i, v in enumerate(self.plot_data):
                x = (i / (len(self.plot_data) - 1)) * w
                y = mid_y - (v * scale_y)
                pts.extend([x, y])
                
            if len(pts) >= 4: 
                self.canvas.create_line(pts, fill="#00ff00", width=1.5)
                
        self.after(30, self.update_plot)

if __name__ == "__main__":
    app = LaserCollectorApp(); app.mainloop()