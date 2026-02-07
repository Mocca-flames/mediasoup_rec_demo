# setup.py
import urllib.request
import os

print("Downloading mediasoup-client...")

# Use jsdelivr with correct path
url = "https://cdn.jsdelivr.net/npm/mediasoup-client@3.7.6/lib/index.js"

try:
    urllib.request.urlretrieve(url, "mediasoup-client.js")
    print("✓ Downloaded mediasoup-client.js")
except Exception as e:
    print(f"Download failed: {e}")
    print("Trying alternative...")
    
    # Alternative: Use unpkg with correct path
    url2 = "https://unpkg.com/mediasoup-client@3/dist/mediasoup-client.js"
    urllib.request.urlretrieve(url2, "mediasoup-client.js")
    print("✓ Downloaded from alternative source")

# Create test HTML
html = """<!DOCTYPE html>
<html>
<head>
  <script src="mediasoup-client.js"></script>
</head>
<body>
<h2>Listener Test</h2>
<button id="start">Start Listening</button>
<audio id="audio" autoplay></audio>
<div id="status"></div>

<script>
(function() {
    const status = document.getElementById('status');
    status.innerHTML = 'Checking library... ' + (typeof mediasoupClient);
    
    if (typeof mediasoupClient === 'undefined') {
        status.innerHTML = '<span style="color:red">ERROR: mediasoup-client not loaded!</span>';
        return;
    }
    
    status.innerHTML = '<span style="color:green">✓ Library loaded</span>';
    
    const ws = new WebSocket("ws://192.168.8.102:3000");
    let device, recvTransport;
    
    document.getElementById('start').onclick = async () => {
      console.log('Starting...');
      device = new mediasoupClient.Device();
      
      ws.send(JSON.stringify({
        method: 'join',
        data: { roomId: 'studio', peerId: 'listener-1' }
      }));
    };
    
    ws.onmessage = async (e) => {
      const msg = JSON.parse(e.data);
      console.log('Received:', msg.method);
      status.innerHTML = 'Last: ' + msg.method;
      
      if (msg.method === 'joined') {
        ws.send(JSON.stringify({ method: 'getRouterRtpCapabilities', data: {} }));
      }
      
      if (msg.method === 'routerRtpCapabilities') {
        await device.load({ routerRtpCapabilities: msg.data.capabilities });
        ws.send(JSON.stringify({ method: 'createTransport', data: { direction: 'recv' } }));
      }
      
      if (msg.method === 'transportCreated') {
        recvTransport = device.createRecvTransport(msg.data);
        recvTransport.on('connect', ({ dtlsParameters }, callback) => {
          ws.send(JSON.stringify({ method: 'connectTransport', data: { transportId: msg.data.id, dtlsParameters } }));
          callback();
        });
      }
      
      if (msg.method === 'newProducer') {
        ws.send(JSON.stringify({
          method: 'consume',
          data: { transportId: recvTransport.id, producerId: msg.data.producerId, rtpCapabilities: device.rtpCapabilities }
        }));
      }
      
      if (msg.method === 'consumed') {
        const consumer = await recvTransport.consume(msg.data);
        document.getElementById('audio').srcObject = new MediaStream([consumer.track]);
        status.innerHTML = '<span style="color:green">✓ Playing audio</span>';
      }
    };
})();
</script>
</body>
</html>"""

with open('index.html', 'w') as f:
    f.write(html)

print("✓ Created index.html")
print("\nRun: python -m http.server 8080")
print("Open: http://localhost:8080")