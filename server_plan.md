MEDIASOUP SERVER - COMPLETE PLAN

ARCHITECTURE OVERVIEW
Android DJ App ←→ Mediasoup Server ←→ FM Studio Receiver
                        ↕
                  Phone Caller (Mix-Minus)

PHASE 1: PROJECT SETUP
Dependencies:
```json
{
  "mediasoup": "^3.14.0",
  "express": "^4.18.2",
  "ws": "^8.16.0",
  "ioredis": "^5.3.0",
  "dotenv": "^16.4.0",
  "uuid": "^9.0.1"
}
```

**Directory Structure:**
```
/server
  /src
    /config      - mediasoup config
    /handlers    - websocket handlers
    /managers    - session, transport, producer managers
    /utils       - logging, helpers
  server.js      - entry point
  .env
```

**Environment Config (.env):**
```
PORT=3000
WS_PORT=3001
MEDIASOUP_LISTEN_IP=0.0.0.0
MEDIASOUP_ANNOUNCED_IP=your.public.ip
RTC_MIN_PORT=40000
RTC_MAX_PORT=49999
LOG_LEVEL=debug
```

PHASE 2: MEDIASOUP WORKER INITIALIZATION
Goal: Create mediasoup workers and routers
Tasks:

Initialize workers (CPU cores - 1)
Create one Router per worker
Configure codec capabilities (Opus only)
Worker load balancing

Worker Config:
```javascript
{
  logLevel: 'warn',
  logTags: ['info', 'ice', 'dtls', 'rtp', 'srtp'],
  rtcMinPort: 40000,
  rtcMaxPort: 49999
}
```
Router Codecs:
```json
[
  {
    kind: 'audio',
    mimeType: 'audio/opus',
    clockRate: 48000,
    channels: 2
  }
]
```
Test: Workers created, routers initialized, log RTP capabilities

PHASE 3: WEBSOCKET SERVER
Goal: Handle client connections
Tasks:

Create WebSocket server (ws library)
Client connection handling
Message routing (request/response/notification)
Connection state tracking
Heartbeat/ping-pong

Client Types:

dj - Android app
studio - FM Studio receiver
caller - Phone caller (future)

Message Protocol:
```javascript
{
  type: 'request',
  id: 'uuid',
  method: 'getRouterRtpCapabilities',
  data: {}
}
```
Test: Multiple clients connect, send/receive messages, disconnect gracefully

PHASE 4: ROUTER RTP CAPABILITIES
Goal: Send router capabilities to clients
Handler: getRouterRtpCapabilities
Tasks:

Receive request from client
Get router RTP capabilities
Send response with codec info

Response:
```javascript
{
  type: 'response',
  id: 'same-uuid',
  data: {
    routerRtpCapabilities: router.rtpCapabilities
  }
}
```
Test: Android/Studio receive capabilities, Device.load() succeeds

PHASE 5: TRANSPORT CREATION
Goal: Create WebRTC transports for clients
Handler: createWebRtcTransport
Tasks:

Create WebRtcTransport on router
Store transport reference (Map by client ID)
Return transport parameters
Handle transport events (routerclose, @close)

Transport Config:
```javascript
{
  listenIps: [
    {
      ip: '0.0.0.0',
      announcedIp: process.env.MEDIASOUP_ANNOUNCED_IP
    }
  ],
  enableUdp: true,
  enableTcp: false,
  preferUdp: true,
  initialAvailableOutgoingBitrate: 1000000
}
```
Response:
```javascript
{
  id: transport.id,
  iceParameters: transport.iceParameters,
  iceCandidates: transport.iceCandidates,
  dtlsParameters: transport.dtlsParameters
}
```
Test: Android creates SendTransport, Studio creates RecvTransport

PHASE 6: TRANSPORT CONNECTION
Goal: Complete DTLS handshake
Handler: connectTransport
Request Data:
```javascript
{
  transportId: 'transport-id',
  dtlsParameters: { ... }
}
```
Tasks:

Find transport by ID
Call transport.connect({ dtlsParameters })
Return success response

Test: Transport state changes to 'connected', ICE connected

PHASE 7: PRODUCER CREATION (DJ)
Goal: Receive audio from Android DJ
Handler: produce
Request Data:
```javascript
{
  transportId: 'transport-id',
  kind: 'audio',
  rtpParameters: { ... }
}
```
Tasks:

Find transport by ID
Create producer: transport.produce({ kind, rtpParameters })
Store producer (Map by DJ session ID)
Emit notification to FM Studio (new producer available)
Return producer ID

Producer Storage:
```javascript
sessions.set(djId, {
  djId,
  producerId: producer.id,
  producer,
  transport,
  status: 'active',
  startTime: Date.now()
})
```
Notification to Studio:
```javascript
{
  type: 'notification',
  method: 'newProducer',
  data: {
    djId,
    producerId: producer.id
  }
}
```
Test: Server receives audio from Android, logs producer created

PHASE 8: CONSUMER CREATION (FM STUDIO)
Goal: Forward DJ audio to FM Studio
Handler: consume
Request Data:
```javascript
{
  transportId: 'recv-transport-id',
  producerId: 'dj-producer-id',
  rtpCapabilities: { ... }
}
```
Tasks:

Find producer by ID
Check if Studio can consume: router.canConsume()
Create consumer: transport.consume({ producerId, rtpCapabilities })
Store consumer reference
Return consumer parameters

Response:
```javascript
{
  id: consumer.id,
  producerId: consumer.producerId,
  kind: consumer.kind,
  rtpParameters: consumer.rtpParameters
}
```
Auto-Resume Consumer:
```javascript
// Consumers start paused
await consumer.resume()
```
Test: FM Studio plays DJ audio in real-time

PHASE 9: SESSION MANAGEMENT
Goal: Track active DJ sessions
Data Structure:
```javascript
{
  sessionId: 'uuid',
  djId: 'dj-client-id',
  djTransport: Transport,
  djProducer: Producer,
  studioConsumers: [Consumer],
  status: 'active|paused|ended',
  startTime: timestamp,
  metadata: {
    djName: 'DJ Name',
    showName: 'Show Name'
  }
}
```

**Handlers:**
- `startSession` - Create new session
- `endSession` - Close session, cleanup
- `pauseSession` - Pause producer
- `resumeSession` - Resume producer
- `getActiveSessions` - List for Studio

**Cleanup on Disconnect:**
1. Close all producers
2. Close all consumers
3. Close all transports
4. Remove from sessions map
5. Notify other clients

**Test:** Session lifecycle works, cleanup on disconnect

---

## **PHASE 10: MIX-MINUS IMPLEMENTATION**

**Goal:** Handle caller audio without feedback

**Architecture:**
```
DJ Producer (djAudio)
    ↓
Studio Consumer (hears: djAudio + callerAudio)
    ↓
Caller Producer (callerAudio)
    ↓
DJ Consumer (hears: callerAudio ONLY)
Caller Consumer (hears: djAudio ONLY)
```
Session with Mix-Minus:
```javascript
{
  sessionId: 'uuid',
  djProducer: Producer,        // DJ mic
  callerProducer: Producer,    // Caller voice
  djConsumer: Consumer,        // DJ hears caller
  callerConsumer: Consumer,    // Caller hears DJ
  studioConsumer1: Consumer,   // Studio hears DJ
  studioConsumer2: Consumer    // Studio hears caller
}
```
Handler: addCaller
Tasks:

Create caller transport
Create caller producer (caller's audio)
Create consumer for DJ (consumes caller audio)
Create consumer for caller (consumes DJ audio, NOT caller)
Create consumer for studio (consumes both)

Key Logic:
```javascript
// DJ hears ONLY caller
djConsumer = await djTransport.consume({
  producerId: callerProducer.id,
  rtpCapabilities: djRtpCapabilities
})

// Caller hears ONLY DJ (NOT their own voice)
callerConsumer = await callerTransport.consume({
  producerId: djProducer.id,
  rtpCapabilities: callerRtpCapabilities
})
```
Test: DJ hears caller, caller hears DJ, no echo/feedback

PHASE 11: STUDIO ADMIN CONTROLS
Goal: FM Studio controls DJ sessions
Handlers:

activateSession - Allow DJ to go live
deactivateSession - Force DJ offline
scheduleSession - Set time slot
getSchedule - Fetch upcoming sessions

Authorization:
```javascript
{
  role: 'studio_admin',
  permissions: ['activate', 'deactivate', 'schedule']
}
```
Simple Token Auth:
```javascript
// On connect
{
  type: 'request',
  method: 'authenticate',
  data: {
    token: 'studio-admin-token',
    role: 'studio'
  }
}
```
Test: Studio activates DJ, DJ receives notification, can go live

PHASE 12: SCHEDULING SYSTEM
Goal: Automate session activation
Storage: Redis or JSON file
Schedule Format:
```javascript
{
  scheduleId: 'uuid',
  djId: 'dj-123',
  startTime: '2026-02-05T10:00:00Z',
  endTime: '2026-02-05T12:00:00Z',
  autoStart: true,
  status: 'pending|active|completed'
}
```
Cron Job:
```javascript
// Check every minute
setInterval(() => {
  const now = Date.now()
  schedules.forEach(schedule => {
    if (schedule.startTime <= now && schedule.status === 'pending') {
      activateSession(schedule.djId)
      schedule.status = 'active'
    }
  })
}, 60000)
```
Test: Scheduled session auto-activates at set time

PHASE 13: MONITORING & STATS
Goal: Track server health and usage
Metrics:

Active sessions count
Total bandwidth (in/out)
Packet loss per transport
Latency estimates
CPU/Memory usage

Stats Collection:
```javascript
// Per producer
const stats = await producer.getStats()
// { bytesSent, packetsSent, nackCount, ... }

// Per consumer
const stats = await consumer.getStats()
// { bytesReceived, packetsLost, jitter, ... }
```

**Monitoring Endpoint:**
```
GET /api/stats
Response:
```javascript
{
  activeSessions: 2,
  totalProducers: 2,
  totalConsumers: 4,
  uptime: 86400,
  workers: [
    { pid: 1234, usage: '45%' }
  ]
}
```
Test: Stats endpoint returns real-time data

PHASE 14: ERROR HANDLING & RECOVERY
Goal: Graceful failure handling
Transport Errors:

dtlsfailed → Notify client, close transport
icefailed → Attempt reconnect
iceconnectionstatechange → Log state changes

Producer Errors:

transportclose → Remove producer, notify consumers
@close → Cleanup references

Consumer Errors:

transportclose → Remove consumer
producerclose → Notify FM Studio

Network Disruption:

Detect DJ disconnect
Pause session (don't close immediately)
Wait 30s for reconnect
Auto-resume if reconnected
Close after timeout

Test: Kill DJ connection, server handles gracefully, no crashes

PHASE 15: LOGGING & DEBUGGING
Goal: Comprehensive logging
Log Levels:

debug - All events
info - Session lifecycle
warn - Recoverable errors
error - Critical failures

Key Logs:
```javascript
logger.info('Session started', { djId, sessionId })
logger.debug('Producer created', { producerId, kind })
logger.warn('Transport ICE failed', { transportId })
logger.error('Worker died', { workerId, pid })
```
Log Storage:

Console (development)
File rotation (production)
Optional: Cloud logging (CloudWatch, Datadog)

Test: All events logged correctly, log rotation works

PHASE 16: SECURITY
Goal: Secure server access
Tasks:

WebSocket over TLS (wss://)
Token-based authentication
Rate limiting (prevent spam)
IP whitelisting (optional)
Session tokens (expire after 24h)

Simple Token Auth:
```javascript
// DJ connects
{
  method: 'authenticate',
  data: {
    djId: 'dj-123',
    token: 'generated-token'
  }
}

// Server validates
if (validTokens.has(token)) {
  client.authenticated = true
  client.djId = djId
}
```
Test: Unauthorized clients rejected, valid clients accepted

PHASE 17: DEPLOYMENT
Goal: Production-ready server
Tasks:

PM2 process manager
Nginx reverse proxy (optional)
Firewall configuration (UFW)
SSL certificate (Let's Encrypt)
Auto-restart on crash
Log rotation

PM2 Config:
```json
{
  "name": "mediasoup-server",
  "script": "server.js",
  "instances": 1,
  "exec_mode": "fork",
  "env": {
    "NODE_ENV": "production"
  }
}
```
Firewall Rules:
```bash
ufw allow 3000/tcp  # HTTP
ufw allow 3001/tcp  # WebSocket
ufw allow 40000:49999/udp  # RTC
```
Test: Server runs 24/7, auto-restarts on crash

PHASE 18: OPTIMIZATION
Goal: Maximize performance
Tasks:

Audio quality settings (Opus bitrate)
Connection quality monitoring
Adaptive streaming (future)
Bandwidth estimation
Network traversal optimization (TURN)

Audio Config:
```javascript
// Opus encoder options
const encOptions = {
  opus: {
    bitrate: 128,
    complexity: 10,
    signal: 'music'
  }
}
```

**Quality Levels:**
- Low (64kbps) - Mobile networks
- Medium (128kbps) - Standard quality
- High (256kbps) - Studio quality

Test: Clear audio at various network conditions

---

## **PRODUCTION CHECKLIST**

### **Pre-Launch**
- [ ] Server stress tested (100+ connections)
- [ ] Firewall configured
- [ ] SSL certificates installed
- [ ] Monitoring alerts set up
- [ ] Backup strategy implemented
- [ ] Documentation complete

### **Daily Operations**
- [ ] Check server logs
- [ ] Monitor active sessions
- [ ] Review error rates
- [ ] Check disk space
- [ ] Verify backups

### **Emergency Procedures**
- [ ] Kill switch for all sessions
- [ ] Graceful shutdown procedure
- [ ] Rollback plan
- [ ] Incident response guide

---

## **API REFERENCE**

### **Client → Server Messages**

#### Request
```javascript
{
  type: 'request',
  id: 'uuid',
  method: 'methodName',
  data: { /* parameters */ }
}
```

#### Response
```javascript
{
  type: 'response',
  id: 'same-uuid',
  data: { /* result */ }
}
```

#### Error
```javascript
{
  type: 'error',
  id: 'same-uuid',
  error: {
    name: 'ErrorName',
    message: 'Human readable message'
  }
}
```

#### Notification (Server → Client)
```javascript
{
  type: 'notification',
  method: 'eventName',
  data: { /* payload */ }
}
```

### **Method Reference**

| Method | Direction | Description |
|--------|-----------|-------------|
| getRouterRtpCapabilities | Client → Server | Get supported codecs |
| createWebRtcTransport | Client → Server | Create send/recv transport |
| connectTransport | Client → Server | Complete DTLS handshake |
| produce | DJ → Server | Start sending audio |
| consume | Studio → Server | Start receiving audio |
| startSession | Studio → Server | Begin DJ session |
| endSession | Studio → Server | End DJ session |

---

## **TROUBLESHOOTING**

### **Common Issues**

**No audio:**
- Check producer/consumer state
- Verify codec capabilities match
- Check network firewall

**High latency:**
- Verify TURN server configuration
- Check geographic distance
- Monitor bandwidth usage

**Connection drops:**
- Check heartbeat timeout
- Verify client network stability
- Review server logs for errors

### **Debug Commands**
```bash
# Check active connections
netstat -an | grep 3001

# Monitor logs
tail -f /var/log/mediasoup.log

# Check worker processes
ps aux | grep mediasoup

# Test WebSocket connectivity
wscat -c ws://localhost:3001
```

---

## **FUTURE ENHANCEMENTS**

- Video support (Webcam, screenshare)
- Multiple DJ support (battle mode)
- Recording functionality
- Live audience (listeners)
- Chat system
- Playlist management
- Analytics dashboard
- Mobile apps (iOS)
