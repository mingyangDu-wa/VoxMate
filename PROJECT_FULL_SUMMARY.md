# VoxMate 项目全流程总结

---

## 一、项目目标

用 95 条中文录音实现语音克隆，构建一个俏皮语音提醒助手：读取 iPhone 日历 → DeepSeek 生成俏皮文案 → 克隆语音合成 → 通知推送。最终用户为开发者的伴侣（iPhone 16 Pro Max, iOS 26.5）。

---

## 二、技术栈总览

| 层级 | 技术 |
|------|------|
| TTS 推理（最终方案） | IndexTTS V1（GPT 700MB + BigVGAN 525MB），WSL conda env `index-tts` |
| TTS 训练（尝试→放弃） | Coqui TTS 0.22.0 / XTTS v2（GPTTrainer, 518M 参数），WSL conda env `coqui` |
| LLM 文案生成 | DeepSeek v4-pro（通过 OpenAI 兼容 API） |
| LLM 对话 | DeepSeek v4-pro（chat_reply, temperature 0.9） |
| 服务端框架 | Python FastAPI（Windows 原生运行） |
| 语音数据 | 95 条中文 WAV，22050Hz 单声道，4-10 秒/条 |
| iOS 客户端 | SwiftUI 原生（14+ Swift 文件），Xcode 直连安装 |
| iOS 语音识别 | SFSpeechRecognizer（端侧免费，zh-CN） |
| iOS 音频播放 | AVAudioPlayer(contentsOf:) + AVAudioSession.playback |
| 内网穿透 | ngrok（免费版），暴露 localhost:8000 到公网 |
| 本地环境 | Windows 11 + WSL2 Ubuntu + RTX 4060 Laptop 8GB |
| Mac | 借用，仅用于 Xcode 编译签名 |

---

## 三、阶段一：XTTS v2 训练（失败 → 放弃）

### 3.1 训练尝试

| 次数 | 平台 | 关键配置 | 结果 |
|------|------|---------|------|
| 第 1 次 | WSL2 CPU | text_ce=0.01, MultiStepLR(永不到达), epochs=10 | "呜呜呜"噪音 |
| 第 2 次 | WSL2 CPU | text_ce=0.5, CosineAnnealingLR, epochs=50, 7小时 | loss_text_ce 2.86→0.23，但输出依然不可辨识 |
| AutoDL | 云 GPU 4090 | 未完成 | 放弃，兼容性问题太多 |

### 3.2 环境兼容性补丁（6 个）

| # | 文件 | 问题 | 修改 |
|---|------|------|------|
| 1 | `arch_utils.py` | `LogitsWarper` 不存在（4.50+ 改名） | 改为 `LogitsProcessor` |
| 2 | `stream_generator.py` | `BeamSearchScorer` 从顶层移除 | 从 `transformers.generation` 导入 |
| 3 | `io.py` | torch 2.6+ `weights_only=True` 默认 | 加 `weights_only=False` |
| 4 | `gpt_inference.py` | 4.50+ `PreTrainedModel` 不再继承 `GenerationMixin` | 显式继承 `GenerationMixin` |
| 5 | 音频加载 | torchaudio 2.11+ 需 FFmpeg，WSL 没有 | 改用 `soundfile.read()` |
| 6 | 同 #4 | 同 #4 | 同 #4 |

关键教训：monkey-patch 对 transformers 的 `_LazyModule` 无效，必须直接编辑 TTS 安装目录下的源文件。

### 3.3 根因分析

| 根因 | 严重度 | 解释 |
|------|--------|------|
| `text_ce_weight=0.01` | 致命 | 文本损失权重仅为 mel 损失的 1/100，模型学会"发出人声"但完全忽略文字 |
| `MultiStepLR` 永不到达 | 高 | milestones=[90万, 270万, 540万] 步，但 80 条数据每 epoch 仅 10 步 |
| 数据量不足 | 致命 | 95 条对 518M 参数模型远远不够（官方建议 30 分钟起步） |
| 过拟合 | 高 | train text_ce 降到 0.23 但 eval 升到 2.65，泛化能力为零 |
| 无梯度裁剪 | 中 | 梯度爆炸可能破坏预训练权重 |

### 3.4 训练结论

**XTTS v2 微调路线放弃。** 95 条数据从根本上不足以微调 518M 参数模型。训练 7 小时后输出依然不可辨识。

---

## 四、阶段二：转向 IndexTTS V1 零样本推理（成功）

放弃训练后，发现 IndexTTS V1 **开箱即用**即可高质量克隆参考音频音色，不需要微调。

### 4.1 V1 vs V2 对比

| 维度 | IndexTTS V1 | IndexTTS V2 |
|------|------------|------------|
| 模型大小 | GPT 700MB + BigVGAN 525MB | GPT 3.5GB + S2Mel 1.2GB + QwenEmo 1.2GB |
| 推理速度 | 3.7s, RTF 0.78 | ~9s, RTF ~2.5 |
| 音色保真度 | **优秀** — mel 频谱直入 GPT | 较差 — wav2vec2 语义层，丢失音色 |
| 情绪控制 | 无 | 支持 8 维情感向量 |
| 结论 | **生产使用** | 音色是刚需，情绪是锦上添花 → 放弃 |

### 4.2 关键发现

V1 的 speaker conditioning 使用原始 mel 频谱→GPT，天然保留音色信息。V2 从 wav2vec2 第 17 层提取的是**语义特征**，speaker style 只在 S2Mel 阶段注入，GPT 生成韵律时完全没有音色引导。

### 4.3 推理架构

创建 `infer.py`（CLI + Python API 双模式）+ `tts_server.py`（WSL 常驻 HTTP 服务，端口 8765）。模型加载一次后常驻 GPU 显存，每次推理 ~2s。

---

## 五、阶段三：服务端搭建（成功）

### 5.1 架构

```
iPhone ← ngrok ← Windows FastAPI (:8000) ← WSL TTS Server (:8765)
                       ↓
                  DeepSeek API (云端)
```

关键设计决策：WSL TTS 不通过 subprocess 每次冷启动（17-20s），而是常驻 HTTP 服务（~6s）。

### 5.2 路由结构（重构版）

```
voxmate_server/
├── main.py                    # FastAPI + CORS + StaticFiles + lifespan
├── routers/
│   ├── health.py              # GET /health → {"status":"ok","llm":"deepseek"}
│   ├── tts.py                 # POST /tts/synthesize
│   ├── reminder.py            # POST /reminder/generate, GET /reminder/upcoming
│   └── chat.py                # WebSocket /chat/ws, POST /chat/send
├── services/
│   ├── tts_engine.py           # → WSL HTTP（含 iOS WAV 格式转换 + 文本清洗）
│   ├── llm_engine.py           # → DeepSeek + fallback 模板 + 对话回复
│   ├── reminder.py             # 编排 + JSON 缓存（空 URL 不缓存保护）
│   ├── scheduler.py            # 后台预生成（每 3 分钟）
│   └── mock_events.py          # 模拟日历事件
└── models/
    └── schemas.py              # Pydantic 模型
```

### 5.3 DeepSeek 集成

- 模型：`deepseek-v4-pro`
- API 兼容 OpenAI SDK
- System prompt 调优为俏皮亲昵风格
- API 故障时自动降级到内置模板（保证不崩溃）
- API Key 在 `start_services.bat` 中设置（开发阶段）

### 5.4 服务端关键修复（Claude 会话期间）

| 修复 | 文件 | 问题 | 方案 |
|------|------|------|------|
| iOS WAV 格式转换 | `tts_engine.py` | IndexTTS 输出 24kHz float32 WAV → iOS 不兼容 | 重采样 44100Hz + 16-bit PCM + wave 模块写 WAVEFORMATEX header |
| 文本清洗 | `tts_engine.py` | 英文事件标题导致 IndexTTS `torch.cat` 崩溃 | `_clean_text_for_tts()` 过滤拉丁字符 |
| 空 text 保护 | `reminder.py` | DeepSeek 返回空文本时仍调 TTS → CUDA assert | `if text.strip()` 检查，空文本跳过 TTS |
| 失败缓存保护 | `reminder.py` | `audio_url=""` 的条目被缓存 → 永久返回失败 | 只缓存有有效 `audio_url` 的成功条目 |
| 缓存文件缺失处理 | `reminder.py` | 缓存指向已删除的音频文件 | `os.path.exists()` 检查 + 失效条目自动移除 |
| CUDA 模型崩溃 | `tts_server.py` | `torch.cat` 错误后 GPU 状态损坏 | 彻底 kill WSL 进程 + 重载模型 |

### 5.5 开机自启动

- WSL TTS Server：`start_services.bat` → `wsl bash -c "nohup python tts_server.py ..."`
- Windows FastAPI：同上 bat → `python -m uvicorn main:app`
- 幂等：重复运行不会双开

---

## 六、阶段四：iOS 客户端（完成）

### 6.1 构建方式

- 14+ 个 Swift 文件，组织为 App/Views/Services/Models
- Tab 式 UI：Reminders（日历提醒）+ Chat（对话）
- 分发：Xcode 直连 iPhone（免费 Apple ID，7 天重签）

### 6.2 iOS ↔ 服务端 API 契约

```
POST /reminder/generate
Request:  {"events": [{"id":"..","title":"..","start_time":"..","type":".."}], "advance_minutes":15, "force":false}
Response: {"audios": [{"event_id":"..","event_title":"..","event_time":"..","text":"..","audio_url":"/static/audio/tts_xxx.wav","cached":false}]}

POST /chat/send
Request:  {"message": "用户消息"}
Response: {"text": "DeepSeek 回复", "audio_url": "/static/audio/tts_xxx.wav"}
```

### 6.3 音频播放问题 — 完整排障历程（9 次迭代）

这是整个项目最棘手的问题，跨越了 3 种播放器、4 种 WAV 格式、多种 AudioSession 配置。

| # | 方案 | 结果 | 错误/现象 |
|---|------|------|----------|
| 1 | `AVAudioPlayer(data:)` + 原始 IndexTTS 输出（24kHz float32） | 失败 | OSStatus -50 (paramErr) |
| 2 | 转 PCM_16 24000Hz（soundfile 写） | 失败 | OSStatus -50 |
| 3 | 重采样 44100Hz + wave 模块写 WAVEFORMATEX | 失败 | OSStatus -50 |
| 4 | 重采样 44100Hz + scipy.io.wavfile（→ WAVEFORMATEXTENSIBLE） | 失败 | OSStatus -12785 (kAudioFileUnsupportedFileTypeError) |
| 5 | 切回 wave 模块 WAVEFORMATEX + `AVPlayer(url:)` 替代 AVAudioPlayer | 间歇性无声 | 无报错，但 ARC 提前回收 AVPlayer |
| 6 | `AVPlayer(url:)` + `@State` 保留引用 | 间歇性无声 | NSTemporaryDirectory 文件被系统清理 |
| 7 | `AVAudioPlayer(contentsOf:)` + `@State` + cachesDirectory + `.atomic` 写入 | **有声音了**！ | 间歇性（文件未完全落盘） |
| 8 | 加 `AVAudioSession.setCategory(.playback)` + `.defaultToSpeaker` | 报错 | `.defaultToSpeaker` 只能在 playAndRecord 下用 |
| 9 | 回退到纯 `.playback`（去掉 defaultToSpeaker） | **✅ 稳定** | — |

**最终方案**：
```swift
// 1. 下载数据 → 原子写入 Caches 目录（确保完全落盘）
let caches = FileManager.default.urls(for: .cachesDirectory, in: .userDomainMask)[0]
let tmp = caches.appendingPathComponent("voxmate_\(UUID().uuidString).wav")
try data.write(to: tmp, options: .atomic)

// 2. AVAudioPlayer(contentsOf:) 同步加载文件 URL
// 3. @State 强引用防止 ARC 回收
try AVAudioSession.sharedInstance().setCategory(.playback)
try AVAudioSession.sharedInstance().setActive(true)
self.audioPlayer = try AVAudioPlayer(contentsOf: tmp)
self.audioPlayer?.prepareToPlay()
self.audioPlayer?.play()
```

**根因总结**：不是格式问题（24000Hz 理论可行），而是三个 factor 叠加：
1. `AVAudioPlayer(data:)` 对非标准 WAV 的边界校验比 `contentsOf:` 严格
2. `Data.write(to:)` 没有 `.atomic` 选项时可能未完全落盘就被读取
3. `NSTemporaryDirectory()` 文件可能被系统提前回收

### 6.4 通知问题 — 排障与修复

| # | 尝试 | 结果 |
|---|------|------|
| 1 | `UNTimeIntervalNotificationTrigger(timeInterval: 5)` 测试通知 | 不弹 |
| 2 | 检查 iPhone 设置 → 通知 → VoxMate | 已开启 |
| 3 | 确认 `requestAuthorization` 回调 `granted=true` | — |
| **4** | **添加 UNUserNotificationCenterDelegate** | **✅ 修复！** |

**根因**：iOS 默认行为是 app 前台时不显示通知 banner（silently delivered）。必须设置 `UNUserNotificationCenter.current().delegate` 并实现 `willPresent` 回调 `completionHandler([.banner, .sound, .badge])`。

### 6.5 自定义通知音

在 `NotificationService.scheduleReminders()` 中实现了自动下载音频 → 保存到 `Library/Sounds/<eventId>.wav` → `UNNotificationSound(named:)` 引用。通知触发时播 VoxMate 语音而非系统默认铃声。下载失败自动 fallback 到 `.default`。

**本地缓存优化**：如果 `Library/Sounds/<eventId>.wav` 已存在（同一事件之前已下载），跳过下载直接复用。日历不变时零额外网络请求。

### 6.6 前台自动刷新 + 缓存策略

- `onAppear` → `loadReminders(force: false)` — 使用服务端预生成缓存
- `onChange(of: scenePhase)` → 前台时 `loadReminders(force: false)` — 自动刷新
- 下拉刷新 → `loadReminders(force: true)` — 强制重新生成
- CalendarService 网络重试（后被移除，因服务稳定后不需要）

### 6.7 已解决的错误总表

| 错误 | 解决 |
|------|------|
| OSStatus -50 (paramErr) | 44100Hz PCM_16 + AVAudioPlayer(contentsOf:) |
| OSStatus -12785 | 从 scipy WAVEFORMATEXTENSIBLE 切回 wave WAVEFORMATEX |
| `FigApplicationStateMonitor signalled err=-19431` | 非致命，不影响播放 |
| 间歇性无声 | `.atomic` 写入 + cachesDirectory + `@State` 强引用 |
| 通知不触发 | UNUserNotificationCenterDelegate + willPresent |
| 提醒时间到没声音 | scheduleReminders + 下载音频到 Library/Sounds + UNNotificationSound(named:) |
| `No audio` 标签 | 服务端缓存空 audio_url + 空 text 调 TTS 导致 CUDA 崩溃 |
| TTS `torch.cat: expected non-empty list of Tensors` | 文本清洗 + 空文本保护 + 失败不缓存 |
| TTS `CUDA error: device-side assert` | WSL 进程完全 kill + 模型重载 |
| 通知 404 | 服务端缓存音频被清后旧 URL 失效；下拉刷新 force-regenerate |
| Xcode 编译 macOS 目标 | 切换 scheme 为 iPhone |
| ATS 拦截 HTTP | Info.plist 加 Allow Arbitrary Loads |
| 开发者不受信任 | iPhone 设置→通用→VPN与设备管理→信任 |
| ngrok 拦截页 | 所有请求加 `ngrok-skip-browser-warning: 1` header |
| 时区错误 | `ISO8601DateFormatter.timeZone = TimeZone.current` |
| SFSpeechRecognizer 崩溃 | Info.plist 加 NSSpeechRecognitionUsageDescription + NSMicrophoneUsageDescription |

---

## 七、阶段五：Chat 对话功能（新增）

### 7.1 架构

```
iPhone ChatView 输入框/语音 → POST /chat/send → DeepSeek chat_reply → TTS → {text, audio_url}
                                                       ↓
                                              [▶ Play 按钮] ← 复用 Reminder 播放链路
```

### 7.2 新增/修改文件

| 层 | 文件 | 功能 |
|----|------|------|
| 服务端 | `services/llm_engine.py` | 新增 `chat_reply()` + `CHAT_SYSTEM_PROMPT`（俏皮聊天风格） |
| 服务端 | `routers/chat.py` | 新增 `POST /chat/send`（文本→DeepSeek→TTS→text+audio_url） |
| iOS | `Models/ChatMessage.swift` | 增加 `audioURL` 字段 |
| iOS | `Services/AudioService.swift` | 完整录音能力：`startRecording()` / `stopRecording()`，16kHz PCM |
| iOS | `Services/NetworkService.swift` | 新增 `sendChatMessage()` |
| iOS | `Views/Chat/ChatView.swift` | 输入框 + 按住录音→SFSpeechRecognizer 转文字 + 发送 + Play 按钮 |
| iOS | Info.plist | 新增：NSSpeechRecognitionUsageDescription、NSMicrophoneUsageDescription |

### 7.3 Chat 功能细节

- **文字发送**：输入框 → 点发送 → POST → 显示回复气泡 + Play 按钮
- **语音发送**：按住麦克风 → SFSpeechRecognizer(zh-CN) 端侧识别 → 松手后自动填入输入框 → 点发送
- **音频播放**：完全复用 Reminder 的 `AVAudioPlayer(contentsOf:)` + `.atomic` + cachesDirectory 稳定方案
- **回退**：DeepSeek API 失败时返回俏皮 fallback 文案（如"哎呀，我想了一下但卡住了"）

---

## 八、关键文件位置

### 服务端
| 文件 | 路径 |
|------|------|
| FastAPI 入口 | `D:\VoxMate-Samples\voxmate_server\main.py` |
| 路由 | `voxmate_server\routers\` (health/tts/reminder/chat) |
| 服务 | `voxmate_server\services\` (llm_engine/tts_engine/reminder/scheduler/mock_events) |
| TTS Server | `D:\VoxMate-Samples\tts_server.py` |
| 推理脚本 | `D:\VoxMate-Samples\infer.py` |
| 启动脚本 | `D:\VoxMate-Samples\start_services.bat` |
| 重启脚本 | `D:\VoxMate-Samples\_restart.bat` |

### iOS
| 文件 | 路径 |
|------|------|
| 完整项目 | `D:\VoxMate-Samples\VoxMate\` |
| App 入口 | `VoxMate/VoxMate/App/VoxMateApp.swift` |
| Tab 容器 | `VoxMate/VoxMate/App/ContentView.swift` |
| 提醒列表 | `VoxMate/VoxMate/Views/Reminders/ReminderListView.swift` |
| 对话界面 | `VoxMate/VoxMate/Views/Chat/ChatView.swift` |
| 聊天气泡 | `VoxMate/VoxMate/Views/Chat/ChatBubble.swift` |
| 通知服务 | `VoxMate/VoxMate/Services/NotificationService.swift` |
| 日历服务 | `VoxMate/VoxMate/Services/CalendarService.swift` |
| 网络服务 | `VoxMate/VoxMate/Services/NetworkService.swift` |
| 音频服务 | `VoxMate/VoxMate/Services/AudioService.swift` |
| Info.plist | `VoxMate/VoxMate/Info.plist`（隐私权限声明） |

---

## 九、启动方式

### 每次开机需开启（3 步）

1. **双击** `D:\VoxMate-Samples\start_services.bat` → 自动启动 WSL TTS + FastAPI
2. **ngrok**（另开 cmd）：`ngrok http 8000 --request-header-add "ngrok-skip-browser-warning: 1"`
3. **iPhone**：Settings → Server URL 填 ngrok Forwarding URL

> TTS 模型加载约 30-60 秒，加载完成后 bat 窗口显示 "VoxMate services are live"。
> 如果 TTS 模型崩溃（CUDA error），跑 `_restart.bat` 彻底重载模型。

---

## 十、当前状态（全部完成）

| 组件 | 状态 |
|------|------|
| WSL TTS Server | ✅ 稳定运行 |
| Windows FastAPI | ✅ 所有路由正常 |
| DeepSeek LLM（提醒） | ✅ 俏皮中文文案 |
| DeepSeek LLM（对话） | ✅ 俏皮闲聊回复 |
| iOS 音频播放 | ✅ 稳定（AVAudioPlayer + .atomic + cachesDirectory） |
| iOS 通知（系统默认声） | ✅ 前台 + 后台均触发 |
| iOS 通知（VoxMate 语音） | ✅ 自动下载 + 本地缓存 + UNNotificationSound(named:) |
| iOS Chat 文字聊天 | ✅ 输入发送 → DeepSeek 回复 + TTS 语音 |
| iOS Chat 语音输入 | ✅ 按住 → SFSpeechRecognizer → 转文字 |
| iOS 前台自动刷新 | ✅ scenePhase 检测 |
| iOS 下拉强制刷新 | ✅ force:true 绕过服务端缓存 |
| ngrok 隧道 | ✅ 正常转发 |
| 音频缓存 | ✅ 重复事件/相同文本秒回 |

---

## 十一、后续目标

1. **WebSocket 流式对话** — `/chat/ws` 已有基础框架，可改为 DeepSeek stream=True 逐 token 推送
2. **云部署** — 从 ngrok 迁移到固定云服务器
3. **永久签名** — 免费 Apple ID 每 7 天需重签
4. **后台音频** — 添加 Background Modes → Audio 使通知音在后台也能播
