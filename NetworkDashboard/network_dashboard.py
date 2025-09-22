import tkinter as tk
from tkinter import ttk, messagebox
import json
import datetime
import speedtest
import requests
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import threading
from ping3 import ping
import time


#this class is handling the network test
class NetworkTester:
    def __init__(self, servers):
        self.servers = servers

#I'm testing the network delay using the ping if the ping is blocked the alternative is using HTTP

    def run_ping(self, server="8.8.8.8"):

        try:
            result = ping(server, timeout=2)
            if result is None:
                return self.http_latency()
            return round(result * 1000, 2)
        except Exception:
            return self.http_latency()

    def http_latency(self, url="https://www.google.com"):

        try:
            start = time.time()
            requests.get(url, timeout=2)
            end = time.time()
            return round((end - start) * 1000, 2)
        except:
            return 0
#Here is the internet speed test (download,upload,ping) in case of any issue  returing an eirror messege.
    def run_speedtest(self):
        try:
            st = speedtest.Speedtest()
            st.get_best_server()
            download = st.download() / 1_000_000
            upload = st.upload() / 1_000_000
            ping_value = st.results.ping
            return {"download": download, "upload": upload, "ping": ping_value}
        except Exception as e:
            return {"error": str(e)}

# Getting the required informations from the API the informations are the public ip address the city name and the internet service provider name and in case of any error returning API request failed.

    def get_ip_info(self):
        try:
            response = requests.get("http://ip-api.com/json", timeout=5)
            if response.status_code == 200:
                data = response.json()
                return {
                    "ip": data.get("query", "N/A"),
                    "city": data.get("city", "N/A"),
                    "country": data.get("country", "N/A"),
                    "isp": data.get("isp", "N/A")
                }
            else:
                return {"error": "API request failed"}
        except Exception as e:
            return {"error": str(e)}


#This class is taking care of storing the information and losding them back in the chart.
#saving the test information in json file and loading the previously saved result.
class DataStorage:
    def __init__(self, filename="network_results.json"):
        self.filename = filename

    def save(self, result):
        try:
            data = self.load()
            data.append(result)
            with open(self.filename, "w") as f:
                json.dump(data, f, indent=4)
        except Exception as e:
            print(f"Error saving file: {e}")

    def load(self):
        try:
            with open(self.filename, "r") as f:
                return json.load(f)
        except FileNotFoundError:
            return []
        except Exception as e:
            print(f"Error loading file: {e}")
            return []


#This class builds the graphical dashboard.
#Buttons (Run Test, Quick Ping Test)
#A results table
#A line chart for ping history
#A label showing public IP & ISP info
class NetworkDashboard:
    def __init__(self, tester, storage):
        self.tester = tester
        self.storage = storage

        self.root = tk.Tk()
        self.root.title("Network Dashboard")
        self.root.geometry("800x600")


        self.ip_label = tk.Label(self.root, text="Fetching network info...", font=("Arial", 12))
        self.ip_label.pack(pady=10)


        self.run_test_btn = ttk.Button(self.root, text="Run Test", command=self.run_test)
        self.run_test_btn.pack(pady=5)


        self.quick_ping_btn = ttk.Button(self.root, text="Quick Ping Test", command=self.quick_ping)
        self.quick_ping_btn.pack(pady=5)


        self.tree = ttk.Treeview(self.root, columns=("timestamp", "ping", "download", "upload"), show="headings")
        self.tree.heading("timestamp", text="Time")
        self.tree.heading("ping", text="Ping (ms)")
        self.tree.heading("download", text="Download (Mbps)")
        self.tree.heading("upload", text="Upload (Mbps)")
        self.tree.pack(expand=True, fill="both")


        self.fig, self.ax = plt.subplots(figsize=(6, 2.5))
        self.canvas = FigureCanvasTkAgg(self.fig, master=self.root)
        self.canvas.get_tk_widget().pack()


        self.ping_values = []

        # Initialize GUI
        self.refresh_table()
        self.update_ip_info()


    # Run the full test (ping + speedtest) on the background thread so the GUI doesn’t freeze while running.
    def run_test(self):
        threading.Thread(target=self._run_test_worker, daemon=True).start()

    def _run_test_worker(self):
        try:
            ping_value = self.tester.run_ping()
            st_result = self.tester.run_speedtest()
            if "error" in st_result:
                messagebox.showwarning("Speedtest Failed", st_result["error"])
                st_result = {"download": 0, "upload": 0, "ping": 0}

            result = {
                "timestamp": datetime.datetime.now().strftime("%H:%M:%S"),
                "ping": ping_value,
                "download": round(st_result["download"], 2),
                "upload": round(st_result["upload"], 2)
            }
            self.storage.save(result)
            self.root.after(0, self.refresh_table)

        except Exception as e:
            self.root.after(0, lambda: messagebox.showerror("Error", str(e)))

#Runing just a quick ping test for faster result.
    def quick_ping(self):
        threading.Thread(target=self._quick_ping_worker, daemon=True).start()

    def _quick_ping_worker(self):
        try:
            ping_value = self.tester.run_ping()
            result = {
                "timestamp": datetime.datetime.now().strftime("%H:%M:%S"),
                "ping": ping_value,
                "download": 0,
                "upload": 0
            }
            self.storage.save(result)
            self.root.after(0, self.refresh_table)
        except Exception as e:
            self.root.after(0, lambda: messagebox.showerror("Error", str(e)))

#Refreshing the results table and redrawing the ping chart
    def refresh_table(self):
        for row in self.tree.get_children():
            self.tree.delete(row)

        self.ping_values = []
        data = self.storage.load()[-10:]
        for entry in data:
            self.tree.insert("", "end", values=(entry["timestamp"], entry["ping"], entry["download"], entry["upload"]))
            self.ping_values.append(entry["ping"])

        self.ax.clear()
        self.ax.plot(self.ping_values, marker="o")
        self.ax.set_title("Ping Over Time (ms)")
        self.ax.set_ylabel("ms")
        self.canvas.draw()

#Updating the IP info label at the top using API response

    def update_ip_info(self):
        ip_info = self.tester.get_ip_info()
        if "error" in ip_info:
            self.ip_label.config(text=f"Error fetching IP info: {ip_info['error']}")
        else:
            self.ip_label.config(
                text=f"Public IP: {ip_info['ip']} | {ip_info['city']}, {ip_info['country']} | ISP: {ip_info['isp']}"
            )

#Starting the dashboard event loop to keep the window running.
    def run(self):
        self.root.mainloop()


#The main event
if __name__ == "__main__":
    servers = ["8.8.8.8", "1.1.1.1"]
    tester = NetworkTester(servers)
    storage = DataStorage()
    dashboard = NetworkDashboard(tester, storage)
    dashboard.run()
