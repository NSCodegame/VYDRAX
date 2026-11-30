import api from './api';
import type {
  ChatRequest,
  ChatResponse,
  Conversation,
  ConversationDetail,
} from '../types';

export const chatbotApi = {
  /** POST /api/assistant/chat */
  sendMessage: (data: ChatRequest): Promise<ChatResponse> =>
    api.post('/api/assistant/chat', data).then((r) => r.data),

  /** GET /api/assistant/conversations */
  listConversations: (params?: Record<string, unknown>): Promise<Conversation[]> =>
    api.get('/api/assistant/conversations', { params }).then((r) => r.data?.conversations ?? r.data),

  /** Alias for listConversations — preferred name used by ChatbotPage */
  getConversations: (params?: Record<string, unknown>): Promise<Conversation[]> =>
    api.get('/api/assistant/conversations', { params }).then((r) => r.data?.conversations ?? r.data),

  /** GET /api/assistant/conversations/{id} */
  getConversation: (id: string): Promise<ConversationDetail> =>
    api.get(`/api/assistant/conversations/${id}`).then((r) => r.data),

  /** DELETE /api/assistant/conversations/{id} */
  deleteConversation: (id: string): Promise<void> =>
    api.delete(`/api/assistant/conversations/${id}`).then((r) => r.data),
};

