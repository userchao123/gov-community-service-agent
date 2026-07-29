<template>
  <div class="app-root">
    <!-- Top Navigation Bar -->
    <header class="top-nav">
      <div class="nav-brand">
        <span class="nav-logo">苏</span>
        <span class="nav-title">苏州某社区政务服务智能助手</span>
      </div>
      <div class="nav-actions">
        <el-button text @click="createNewSession">新建对话</el-button>
      </div>
    </header>

    <div class="main-layout">
      <!-- Left Sidebar: Quick Access -->
      <aside class="quick-sidebar">
        <div class="sidebar-scroll">
          <div class="sidebar-hint">快捷服务入口</div>
          <div
            v-for="cat in quickCategories"
            :key="cat.name"
            class="category-group"
          >
            <div class="category-header" @click="toggleCategory(cat.name)">
              <span class="category-icon">{{ cat.icon }}</span>
              <span class="category-name">{{ cat.name }}</span>
              <span class="category-arrow" :class="{ expanded: expandedCategories[cat.name] }">▸</span>
            </div>
            <div v-show="expandedCategories[cat.name]" class="category-questions">
              <div
                v-for="q in cat.questions"
                :key="q"
                :class="['quick-question', { active: activeQuestion === q }]"
                @click="sendQuery(q)"
              >
                {{ q }}
              </div>
            </div>
          </div>
        </div>
        <div class="sidebar-footer">您也可以直接输入问题咨询</div>
      </aside>

      <!-- Right Chat Area -->
      <main class="chat-area">
        <!-- Current topic hint -->
        <div v-if="activeQuestion" class="topic-hint">
          您正在咨询：{{ activeQuestion }}
        </div>

        <!-- Message List -->
        <div class="message-list" ref="messageListRef">
          <div v-if="messages.length === 0" class="empty-state">
            <div class="welcome-icon">💬</div>
            <h3 class="welcome-title">欢迎使用苏州某社区政务服务智能助手</h3>
            <p class="welcome-desc">
              我是您的政务AI助手，您可以点击左侧快捷问题，或直接输入您的问题，我会为您提供准确的政务服务咨询。
            </p>
          </div>

          <div
            v-for="(msg, index) in messages"
            :key="index"
            :class="['message-row', msg.role]"
          >
            <div :class="['msg-avatar', msg.role === 'user' ? 'user-avatar' : 'ai-avatar']">
              {{ msg.role === 'user' ? '民' : '苏' }}
            </div>
            <div class="message-bubble" v-html="renderMarkdown(msg.content)"></div>
          </div>

          <div v-if="isLoading" class="message-row assistant">
            <div class="msg-avatar ai-avatar">苏</div>
            <div class="message-bubble loading">
              <el-icon class="is-loading"><Loading /></el-icon> 正在为您查询中...
            </div>
          </div>
        </div>

        <!-- Input Area -->
        <div class="input-area">
          <div class="input-row">
            <input
              v-model="inputQuery"
              class="chat-input"
              placeholder="请输入您的问题，例如：身份证到期怎么换领"
              @keydown.enter="handleEnter"
              :disabled="isLoading"
            />
            <button
              class="send-button"
              :disabled="!inputQuery.trim() || isLoading"
              @click="sendQuery(inputQuery)"
            >
              发送
            </button>
          </div>
        </div>

        <!-- Session selector (compact) -->
        <div class="session-bar">
          <span
            v-for="s in sessions"
            :key="s.id"
            :class="['session-tag', { active: currentSessionId === s.id }]"
            @click="switchSession(s.id)"
          >
            {{ s.name }}
          </span>
        </div>
      </main>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, nextTick, onMounted } from 'vue'
import { Plus, ChatDotRound, Service, Position, Loading } from '@element-plus/icons-vue'
import { marked } from 'marked'

// ── Quick-access categories ──────────────────────────────────────
const quickCategories = reactive([
  {
    name: "社保服务",
    icon: "社",
    questions: [
      "灵活就业人员怎么交社保？",
      "社保参保证明怎么打印？",
      "社保跨省转移怎么办理？",
      "养老金资格认证怎么做？"
    ]
  },
  {
    name: "公积金服务",
    icon: "积",
    questions: [
      "公积金租房提取怎么办理？",
      "公积金贷款需要什么材料？",
      "离职了公积金怎么提取？",
      "公积金余额怎么查？"
    ]
  },
  {
    name: "公安户政",
    icon: "政",
    questions: [
      "身份证到期换领要带什么材料？",
      "户口迁移怎么办理？",
      "居住证办理需要什么条件？",
      "无犯罪记录证明怎么开？"
    ]
  },
  {
    name: "不动产服务",
    icon: "房",
    questions: [
      "房产证怎么办理？",
      "二手房过户需要什么材料？",
      "不动产登记证明怎么开？"
    ]
  },
  {
    name: "市场监管",
    icon: "商",
    questions: [
      "个体工商户营业执照怎么办理？",
      "营业执照变更地址怎么办理？",
      "食品经营许可证怎么办？"
    ]
  },
  {
    name: "税务服务",
    icon: "税",
    questions: [
      "个人所得税完税证明怎么开？",
      "灵活就业社保怎么缴费？",
      "代开发票怎么办理？"
    ]
  },
  {
    name: "综合服务",
    icon: "综",
    questions: [
      "怎么预约窗口办事？",
      "老年人优待证怎么办理？",
      "个人档案在哪里查询？",
      "我要投诉/转人工"
    ]
  }
])

// Category expand/collapse state
const expandedCategories = reactive<Record<string, boolean>>({
  "社保服务": true,
  "公积金服务": false,
  "公安户政": false,
  "不动产服务": false,
  "市场监管": false,
  "税务服务": false,
  "综合服务": false,
})

const toggleCategory = (name: string) => {
  expandedCategories[name] = !expandedCategories[name]
}

const activeQuestion = ref('')

// ── Chat state ────────────────────────────────────────────────────
const inputQuery = ref('')
const isLoading = ref(false)
const messageListRef = ref<HTMLElement | null>(null)
const currentSessionId = ref('session_default_1')

interface Message {
  role: 'user' | 'assistant'
  content: string
}

const messages = ref<Message[]>([])
const sessions = ref([
  { id: 'session_default_1', name: '默认会话' }
])

onMounted(() => {})

const createNewSession = () => {
  const newId = `session_${Date.now()}`
  sessions.value.unshift({ id: newId, name: `会话 ${sessions.value.length + 1}` })
  currentSessionId.value = newId
  messages.value = []
  activeQuestion.value = ''
}

const switchSession = (id: string) => {
  if (currentSessionId.value === id) return
  currentSessionId.value = id
  messages.value = []
  activeQuestion.value = ''
}

const renderMarkdown = (text: string) => {
  return marked(text)
}

const scrollToBottom = async () => {
  await nextTick()
  if (messageListRef.value) {
    messageListRef.value.scrollTop = messageListRef.value.scrollHeight
  }
}

const handleEnter = (e: KeyboardEvent) => {
  if (e.shiftKey) return
  if (inputQuery.value.trim() && !isLoading.value) {
    sendQuery(inputQuery.value)
  }
}

const sendQuery = async (query: string) => {
  if (!query.trim()) return

  const text = query.trim()
  inputQuery.value = ''
  activeQuestion.value = text

  messages.value.push({ role: 'user', content: text })
  scrollToBottom()

  isLoading.value = true

  const assistantMessage: Message = { role: 'assistant', content: '' }
  messages.value.push(assistantMessage)
  const currentMsgIndex = messages.value.length - 1

  try {
    const response = await fetch('http://127.0.0.1:5001/api/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        query: text,
        user_id: 'user_1001',
        session_id: currentSessionId.value
      })
    })

    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`)
    }

    const reader = response.body?.getReader()
    const decoder = new TextDecoder('utf-8')
    isLoading.value = false

    if (reader) {
      let buffer = ''
      while (true) {
        const { done, value } = await reader.read()
        if (done) break

        buffer += decoder.decode(value, { stream: true })
        const lines = buffer.split('\n')
        buffer = lines.pop() || ''

        for (const line of lines) {
          if (line.startsWith('data: ')) {
            const dataStr = line.slice(6).trim()
            if (dataStr === '[DONE]') continue
            if (!dataStr) continue

            try {
              const data = JSON.parse(dataStr)
              if (data.content && messages.value[currentMsgIndex]) {
                messages.value[currentMsgIndex].content += data.content
                scrollToBottom()
              }
            } catch (e) {
              console.error('Error parsing SSE data:', e, dataStr)
            }
          }
        }
      }
    }
  } catch (error) {
    console.error('API Error:', error)
    if (messages.value[currentMsgIndex]) {
      messages.value[currentMsgIndex].content = '抱歉，请求失败，请检查后端服务是否正常运行（端口 5001）。'
    }
  } finally {
    isLoading.value = false
    scrollToBottom()
  }
}
</script>

<style scoped>
/* ── Reset & Base ─────────────────────────────────────────────── */
* { box-sizing: border-box; margin: 0; padding: 0; }
body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif; }

/* ── Root Layout ───────────────────────────────────────────────── */
.app-root {
  display: flex;
  flex-direction: column;
  height: 100vh;
  width: 100vw;
  background: #f5f7fa;
  overflow: hidden;
  min-width: 1024px;
}

/* ── Top Navigation ────────────────────────────────────────────── */
.top-nav {
  display: flex;
  align-items: center;
  justify-content: space-between;
  height: 52px;
  padding: 0 20px;
  background: #165DFF;
  color: #fff;
  flex-shrink: 0;
  z-index: 10;
}
.nav-brand {
  display: flex;
  align-items: center;
  gap: 10px;
}
.nav-logo {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 30px; height: 30px;
  background: rgba(255,255,255,0.2);
  border-radius: 6px;
  font-size: 14px;
  font-weight: 700;
}
.nav-title {
  font-size: 16px;
  font-weight: 600;
  letter-spacing: 0.5px;
}
.nav-actions .el-button {
  color: rgba(255,255,255,0.9);
  font-size: 13px;
}

/* ── Main Layout ───────────────────────────────────────────────── */
.main-layout {
  display: flex;
  flex: 1;
  overflow: hidden;
}

/* ── Left Sidebar ──────────────────────────────────────────────── */
.quick-sidebar {
  width: 280px;
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  background: #fafbfc;
  border-right: 1px solid #e8ecf1;
}
.sidebar-scroll {
  flex: 1;
  overflow-y: auto;
  padding: 12px;
}
.sidebar-hint {
  font-size: 12px;
  color: #999;
  padding: 8px 4px 6px;
  letter-spacing: 0.5px;
}
.category-group {
  margin-bottom: 4px;
}
.category-header {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 8px;
  cursor: pointer;
  border-radius: 6px;
  transition: background 0.15s;
  user-select: none;
}
.category-header:hover {
  background: #eef2f7;
}
.category-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 24px; height: 24px;
  background: #165DFF;
  color: #fff;
  border-radius: 4px;
  font-size: 12px;
  font-weight: 600;
  flex-shrink: 0;
}
.category-name {
  font-size: 14px;
  font-weight: 600;
  color: #1d2129;
}
.category-arrow {
  margin-left: auto;
  font-size: 12px;
  color: #86909c;
  transition: transform 0.2s;
}
.category-arrow.expanded {
  transform: rotate(90deg);
}
.category-questions {
  padding-left: 32px;
  padding-bottom: 4px;
}
.quick-question {
  display: block;
  width: 100%;
  text-align: left;
  padding: 8px 10px;
  margin: 2px 0;
  font-size: 13px;
  color: #4e5969;
  background: #fff;
  border: 1px solid #e8ecf1;
  border-radius: 6px;
  cursor: pointer;
  transition: all 0.15s;
  line-height: 1.5;
}
.quick-question:hover {
  background: #e8f0fe;
  border-color: #165DFF;
  color: #165DFF;
}
.quick-question.active {
  background: #165DFF;
  color: #fff;
  border-color: #165DFF;
  font-weight: 500;
}
.sidebar-footer {
  padding: 10px 16px;
  font-size: 12px;
  color: #bbb;
  border-top: 1px solid #e8ecf1;
  text-align: center;
}

/* ── Right Chat Area ───────────────────────────────────────────── */
.chat-area {
  flex: 1;
  display: flex;
  flex-direction: column;
  background: #fff;
  min-width: 0;
}
.topic-hint {
  padding: 8px 20px;
  font-size: 13px;
  color: #165DFF;
  background: #e8f0fe;
  border-bottom: 1px solid #d4e3fc;
}
.message-list {
  flex: 1;
  overflow-y: auto;
  padding: 20px 24px;
  scroll-behavior: smooth;
}
.empty-state {
  min-height: 60%;
  display: flex;
  flex-direction: column;
  justify-content: center;
  align-items: center;
  color: #86909c;
  padding: 40px;
}
.welcome-icon {
  font-size: 48px;
  margin-bottom: 16px;
  opacity: 0.6;
}
.welcome-title {
  font-size: 22px;
  font-weight: 600;
  color: #1d2129;
  margin-bottom: 8px;
}
.welcome-desc {
  font-size: 14px;
  max-width: 420px;
  text-align: center;
  line-height: 1.6;
}

/* ── Messages ──────────────────────────────────────────────────── */
.message-row {
  display: flex;
  gap: 10px;
  margin-bottom: 16px;
  max-width: 80%;
  align-items: flex-start;
}
.message-row.user {
  flex-direction: row-reverse;
  margin-left: auto;
}
.msg-avatar {
  width: 32px; height: 32px;
  border-radius: 8px;
  display: grid;
  place-items: center;
  font-size: 12px;
  font-weight: 700;
  flex-shrink: 0;
}
.user-avatar {
  color: #fff;
  background: #165DFF;
}
.ai-avatar {
  color: #fff;
  background: #00b42a;
}
.message-bubble {
  padding: 12px 16px;
  border-radius: 12px;
  line-height: 1.6;
  font-size: 14px;
  word-break: break-word;
}
.message-row.assistant .message-bubble {
  background: #f5f7fa;
  color: #1d2129;
  border-top-left-radius: 4px;
}
.message-row.user .message-bubble {
  background: #165DFF;
  color: #fff;
  border-top-right-radius: 4px;
}
.message-bubble.loading {
  color: #86909c;
  font-size: 13px;
}
.message-bubble :deep(p) { margin: 0 0 8px 0; }
.message-bubble :deep(p:last-child) { margin: 0; }
.message-bubble :deep(ul), .message-bubble :deep(ol) { padding-left: 20px; margin: 4px 0; }
.message-bubble :deep(pre) {
  background: rgba(0,0,0,0.05);
  padding: 10px;
  border-radius: 6px;
  overflow-x: auto;
  font-size: 13px;
}
.message-bubble :deep(code) { font-family: "SF Mono", "Fira Code", monospace; font-size: 13px; }
.message-bubble :deep(img) { max-width: 100%; border-radius: 6px; }

/* ── Input Area ────────────────────────────────────────────────── */
.input-area {
  padding: 12px 20px 8px;
  border-top: 1px solid #e8ecf1;
  background: #fafbfc;
}
.input-row {
  display: flex;
  gap: 10px;
  align-items: center;
}
.chat-input {
  flex: 1;
  padding: 10px 14px;
  font-size: 14px;
  border: 1px solid #d4d9e0;
  border-radius: 8px;
  outline: none;
  transition: border-color 0.2s;
  font-family: inherit;
  line-height: 1.5;
}
.chat-input:focus {
  border-color: #165DFF;
  box-shadow: 0 0 0 2px rgba(22,93,255,0.1);
}
.chat-input:disabled {
  background: #f5f5f5;
}
.send-button {
  padding: 10px 24px;
  background: #165DFF;
  color: #fff;
  border: none;
  border-radius: 8px;
  font-size: 14px;
  font-weight: 500;
  cursor: pointer;
  transition: background 0.2s;
  white-space: nowrap;
}
.send-button:hover {
  background: #0e4bd5;
}
.send-button:disabled {
  background: #c9d6e8;
  cursor: not-allowed;
}

/* ── Session bar ───────────────────────────────────────────────── */
.session-bar {
  display: flex;
  gap: 6px;
  padding: 6px 20px 8px;
  overflow-x: auto;
  border-top: 1px solid #f0f0f0;
}
.session-tag {
  padding: 4px 10px;
  font-size: 12px;
  color: #86909c;
  background: #f5f7fa;
  border-radius: 4px;
  cursor: pointer;
  white-space: nowrap;
  transition: all 0.15s;
}
.session-tag:hover {
  color: #165DFF;
  background: #e8f0fe;
}
.session-tag.active {
  color: #165DFF;
  background: #e8f0fe;
  font-weight: 500;
}

/* ── Responsive ────────────────────────────────────────────────── */
@media (max-width: 1024px) {
  .quick-sidebar {
    width: 240px;
  }
  .message-row {
    max-width: 90%;
  }
}
@media (max-width: 768px) {
  .quick-sidebar {
    display: none;
  }
  .app-root {
    min-width: 0;
  }
}
</style>
