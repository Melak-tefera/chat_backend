from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse

app= FastAPI()

html= '''
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>WebSocket Client</title>
  <style>
    body { font-family: sans-serif; max-width: 600px; margin: 2rem auto; }
    #status { font-weight: bold; }
    #log { border: 1px solid #ccc; height: 250px; overflow-y: auto; padding: .5rem; margin: 1rem 0; }
    #log div { margin: 2px 0; }
    .sent { color: #0a58ca; }
    .received { color: #198754; }
    .system { color: #888; font-style: italic; }
    input { width: 65%; padding: .4rem; }
    button { padding: .4rem .8rem; }
  </style>
</head>
<body>
  <h2>WebSocket Client</h2>
  <p>Status: <span id="status">Disconnected</span></p>

  <input id="url" value="ws://localhost:8000/ws" style="width:70%">
  <button id="connectBtn">Connect</button>
  <button id="disconnectBtn" disabled>Disconnect</button>

  <div id="log"></div>

  <form id="form">
    <input id="message" placeholder="Type a message..." autocomplete="off" disabled>
    <button id="sendBtn" disabled>Send</button>
  </form>

  <script>
    let ws = null;
    const $ = id => document.getElementById(id);

    function log(text, cls) {
      const d = document.createElement("div");
      d.className = cls;
      d.textContent = text;
      $("log").appendChild(d);
      $("log").scrollTop = $("log").scrollHeight;
    }

    function setConnected(on) {
      $("status").textContent = on ? "Connected" : "Disconnected";
      $("connectBtn").disabled = on;
      $("disconnectBtn").disabled = !on;
      $("message").disabled = !on;
      $("sendBtn").disabled = !on;
    }

    $("connectBtn").onclick = () => {
      ws = new WebSocket($("url").value);
      ws.onopen = () => { setConnected(true); log("Connected", "system"); };
      ws.onmessage = e => log("← " + e.data, "received");
      ws.onerror = () => log("Error occurred", "system");
      ws.onclose = () => { setConnected(false); log("Connection closed", "system"); };
    };

    $("disconnectBtn").onclick = () => ws && ws.close();

    $("form").onsubmit = e => {
      e.preventDefault();
      const msg = $("message").value.trim();
      if (!msg || !ws || ws.readyState !== WebSocket.OPEN) return;
      ws.send(msg);
      log("→ " + msg, "sent");
      $("message").value = "";
    };
  </script>
</body>
</html>
'''

class ConnectionManager:
    def __init__(self):
        self.active_connection: list[WebSocket]=[]
    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connection.append(websocket)
    def disconnect(self, websocket: WebSocket):
        self.active_connection.remove(websocket)
    
    async def send_message(self, message:str, websocket:WebSocket):
        await websocket.send_text(message)
    
    async def broadcast(self, message: str, sender: WebSocket | None = None):
      for connection in list(self.active_connection):
        if connection is sender:
            continue
        try:
            await connection.send_text(message)
        except Exception:
            self.disconnect(connection)
        
manager=ConnectionManager()




@app.get("/")
async def home():
    return HTMLResponse(html)

@app.websocket("/ws")
async def websoket_endpoint(websocket:WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            data= await websocket.receive_text()
            await manager.broadcast(data,  websocket)  
    except WebSocketDisconnect:
        manager.disconnect(websocket)