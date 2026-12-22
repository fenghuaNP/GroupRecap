import { requestJSON } from './http'

export interface QQFriend {
  id: string
  uid: string
  nickname: string
  remark: string
  name: string
}

export interface FriendTask {
  id: string
  account: string
  friend_uid: string
  friend_uin: string
  friend_name: string
  self_name: string
  year: number
  start: number
  end: number
  status: string
  message: string
  error: string
  note: string
  messages: number
  pages: number
  progress: number
  hasSummary: boolean
  created: number
  updated: number
}

export interface FriendMoment {
  messageId: string
  timestamp: number
  date: string
  text: string
  sender: 'self' | 'friend'
  senderName: string
}

export interface FriendSummary {
  summaryVersion: number
  generatedAt: number
  year: number
  title: string
  selfName: string
  friendName: string
  overview: {
    messages: number
    systemMessages: number
    chatDays: number
    bothActiveDays: number
    monthlyAverage: number
    dailyAverage: number
    nightMessages: number
    nightShare: number
    longestStreak: { days: number; start: string | null; end: string | null }
  }
  participants: {
    id: 'self' | 'friend'
    name: string
    messages: number
    share: number
    activeDays: number
    nightMessages: number
    replies: number
    medianReplySeconds: number | null
    initiations: number
  }[]
  monthly: { month: number; self: number; friend: number; total: number }[]
  hourly: { hour: number; self: number; friend: number; total: number }[]
  interaction: {
    turns: number
    replies: number
    replyRate: number
    replyWindowSeconds: number
    newConversationSeconds: number
    sharedPeakHour: number | null
  }
  content: {
    types: Record<string, number>
    words: { text: string; count: number }[]
    emojis: { text: string; count: number }[]
    qqFaces: { text: string; count: number }[]
    repeated: { text: string; count: number }[]
  }
  moments: {
    first: FriendMoment | null
    last: FriendMoment | null
    peakDay: { date: string; count: number } | null
    quotes: FriendMoment[]
  }
  relationship: { balance: number; text: string; points: string[]; disclaimer: string }
  dataQuality: { scope: string; note: string; timezone: string; wordSource: string }
}

export const friendBusy = (status: string) => ['queued', 'running', 'waiting'].includes(status)
export const friendReady = (status: string) => ['complete', 'complete_with_warnings'].includes(status)
export const fetchFriends = (cached = false) => requestJSON<QQFriend[]>(`/friends/list${cached ? '?cached=true' : ''}`)
export const fetchFriendTasks = () => requestJSON<FriendTask[]>('/friends/tasks')
export const fetchFriendTask = (id: string) => requestJSON<FriendTask>(`/friends/tasks/${encodeURIComponent(id)}`)
export const fetchFriendSummary = (id: string) => requestJSON<FriendSummary>(`/friends/tasks/${encodeURIComponent(id)}/summary`)
export const friendExportUrl = (id: string, quotes: boolean) => `/api/friends/tasks/${encodeURIComponent(id)}/summary/export?quotes=${quotes}`

export function friendAction<T = unknown>(path: string, body: unknown = {}) {
  return requestJSON<T>(`/friends${path}`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
  })
}
