import json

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
        self.active_connection: dict[str, WebSocket]={}
    async def connect(self, id:str,websocket: WebSocket):
        await websocket.accept()
        self.active_connection[id]=websocket
    def disconnect(self, id:str,websocket: WebSocket | None = None):
      if websocket is None or self.active_connection.get(id) is websocket:
        self.active_connection.pop(id, None)
    
    async def send_message(self,targets:list[str] ,message:str):
        for t in targets:
          ws= self.active_connection.get(t)
          if ws:
            try:
              await ws.send_text(message)
            except Exception:
              self.disconnect(t, ws)
    async def broadcast(self, message:str):
      await self.send_message(list(self.active_connection), message)
   
        
manager=ConnectionManager()




@app.get("/")
async def home():
    return HTMLResponse(html)

@app.websocket("/ws/{id}")
async def websoket_endpoint(websocket:WebSocket, id:str):
    await manager.connect(id,websocket)
    try:
        while True:
            data= await websocket.receive_text()
            try:
              payload=json.loads(data)
              targets= payload["to"]
              text= f"{id}: {payload["message"]}"
              await manager.send_message(targets,text)
            except (json.JSONDecodeError, KeyError):
              await websocket.send_text("invalid format")
              
    except WebSocketDisconnect:
        manager.disconnect(id, websocket)