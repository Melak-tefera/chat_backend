import json

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse

app= FastAPI()

html = """
<!DOCTYPE html>
<html>
<head>
  <meta charset="UTF-8">
  <title>WebSocket Chat</title>
  <style>
    body { font-family: sans-serif; max-width: 600px; margin: 30px auto; }
    input, button { padding: 8px; margin: 4px 0; }
    #messages { list-style: none; padding: 0; border: 1px solid #ccc;
                height: 250px; overflow-y: auto; padding: 8px; }
    #messages li { margin: 4px 0; }
    #status { font-size: 14px; color: gray; }
  </style>
</head>
<body>
  <h2>WebSocket Chat</h2>

  <div>
    <input id="myId" placeholder="Your id (e.g. alice)">
    <button onclick="connectWS()">Connect</button>
    <button onclick="disconnectWS()">Disconnect</button>
    <div id="status">Not connected</div>
  </div>

  <div>
    <input id="targets" placeholder="Send to (comma separated, e.g. bob,carol)">
    <br>
    <input id="message" placeholder="Message" style="width:70%">
    <button onclick="sendMessage()">Send</button>
  </div>

  <ul id="messages"></ul>

  <script>
    let ws = null;

    function addMessage(text) {
      const li = document.createElement("li");
      li.textContent = text;
      const box = document.getElementById("messages");
      box.appendChild(li);
      box.scrollTop = box.scrollHeight;
    }

    function setStatus(text) {
      document.getElementById("status").textContent = text;
    }

    function connectWS() {
      const id = document.getElementById("myId").value.trim();
      if (!id) { alert("Enter your id first"); return; }
      if (ws) ws.close();

      const proto = location.protocol === "https:" ? "wss" : "ws";
      ws = new WebSocket(`${proto}://${location.host}/ws/${encodeURIComponent(id)}`);

      ws.onopen = () => setStatus("Connected as " + id);
      ws.onmessage = (event) => addMessage(event.data);
      ws.onclose = () => setStatus("Disconnected");
      ws.onerror = () => setStatus("Connection error");
    }

    function disconnectWS() {
      if (ws) ws.close();
    }

    function sendMessage() {
      if (!ws || ws.readyState !== WebSocket.OPEN) {
        alert("Connect first");
        return;
      }
      const to = document.getElementById("targets").value
        .split(",").map(s => s.trim()).filter(Boolean);
      const message = document.getElementById("message").value;
      if (!to.length || !message) return;

      ws.send(JSON.stringify({ to: to, message: message }));
      addMessage("me → " + to.join(", ") + ": " + message);
      document.getElementById("message").value = "";
    }

    document.getElementById("message").addEventListener("keydown", (e) => {
      if (e.key === "Enter") sendMessage();
    });
  </script>
</body>
</html>
"""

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