/**
 * ChatbotPage — VYDRAX Intelligence
 *
 * Split-pane layout:
 *   • Left (~280 px): conversation list
 *   • Right (flex-1): active chat window with message bubbles and input bar
 */

import React, { useState, useRef, useEffect, useCallback } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Bot, MessageSquarePlus, Trash2, Send, Sparkles } from 'lucide-react';

import { Button } from '../components/ui/Button';
import { Spinner } from '../components/ui/Spinner';
import { chatbotApi } from '../services/chatbotApi';
import { formatTimestamp } from '../utils/formatters';
import type { ChatMessage, Conversation, ConversationDetail } from '../types';

// -- Constants ------------------------------------------------------------------

const EXAMPLE_QUERIES = [
  'Show me active critical incidents',
  'How many cameras are offline?',
  'Summarise last 24 hours of incidents',
  'List unresolved high severity alerts',
  'Which locations have the most incidents this week?',
];

// -- Lightweight markdown renderer ---------------------------------------------
// Handles: **bold**, *italic*, `code`, bullet lines (• or -), numbered lines

function renderMarkdown(text: string): React.ReactNode[] {
  const lines = text.split('\n');
  const nodes: React.ReactNode[] = [];

  lines.forEach((line, li) => {
    // bullet line
    const bulletMatch = line.match(/^[•\-\*]\s+(.*)/);
    if (bulletMatch) {
      nodes.push(
        <li key={li} className="ml-4 list-disc text-sm leading-relaxed">
          {inlineFormat(bulletMatch[1])}
        </li>
      );
      return;
    }
    // numbered line
    const numMatch = line.match(/^(\d+)\.\s+(.*)/);
    if (numMatch) {
      nodes.push(
        <li key={li} className="ml-4 list-decimal text-sm leading-relaxed">
          {inlineFormat(numMatch[2])}
        </li>
      );
      return;
    }
    // empty line ? spacing
    if (line.trim() === '') {
      nodes.push(<div key={li} className="h-2" />);
      return;
    }
    // normal paragraph
    nodes.push(
      <p key={li} className="text-sm leading-relaxed">
        {inlineFormat(line)}
      </p>
    );
  });

  return nodes;
}

function inlineFormat(text: string): React.ReactNode[] {
  // Split on **bold**, *italic*, `code`
  const parts = text.split(/(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)/g);
  return parts.map((part, i) => {
    if (part.startsWith('**') && part.endsWith('**'))
      return <strong key={i} className="font-semibold text-text-primary">{part.slice(2, -2)}</strong>;
    if (part.startsWith('*') && part.endsWith('*'))
      return <em key={i} className="italic">{part.slice(1, -1)}</em>;
    if (part.startsWith('`') && part.endsWith('`'))
      return <code key={i} className="px-1 py-0.5 rounded text-xs font-mono bg-bg-primary text-accent-cyan">{part.slice(1, -1)}</code>;
    return <React.Fragment key={i}>{part}</React.Fragment>;
  });
}

// -- Helpers --------------------------------------------------------------------

function TypingIndicator() {
  return (
    <div className="flex items-center gap-1 px-4 py-3">
      {[0, 1, 2].map((i) => (
        <span
          key={i}
          className="w-2 h-2 rounded-full bg-accent-green/60 animate-bounce"
          style={{ animationDelay: `${i * 0.15}s` }}
        />
      ))}
    </div>
  );
}

// -- ConversationItem ----------------------------------------------------------

interface ConversationItemProps {
  conversation: Conversation;
  isSelected: boolean;
  onSelect: (id: string) => void;
  onDelete: (id: string) => void;
}

function ConversationItem({ conversation, isSelected, onSelect, onDelete }: ConversationItemProps) {
  const [hovered, setHovered] = useState(false);

  return (
    <button
      type="button"
      onClick={() => onSelect(conversation.id)}
      onMouseEnter={() => setHovered(true)}
      onMouseLeave={() => setHovered(false)}
      className={[
        'relative w-full text-left rounded-lg px-3 py-2.5 transition-colors duration-150',
        'border',
        isSelected
          ? 'bg-accent-green/10 border-accent-green/50 text-text-primary'
          : 'bg-bg-tertiary border-transparent hover:border-border hover:bg-bg-hover text-text-secondary hover:text-text-primary',
      ].join(' ')}
    >
      <p className="text-sm font-medium truncate pr-6 leading-tight">
        {conversation.title || 'New conversation'}
      </p>
      <p className="text-xs text-text-muted mt-0.5">
        {conversation.message_count > 0
          ? `${conversation.message_count} message${conversation.message_count !== 1 ? 's' : ''}`
          : 'No messages yet'}
      </p>
      <p className="text-xs text-text-muted mt-0.5">
        {formatTimestamp(conversation.updated_at, 'relative')}
      </p>

      {hovered && (
        <span
          role="button"
          tabIndex={0}
          aria-label={`Delete "${conversation.title || 'New conversation'}"`}
          onClick={(e) => { e.stopPropagation(); onDelete(conversation.id); }}
          onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.stopPropagation(); onDelete(conversation.id); } }}
          className="absolute right-2 top-2.5 p-1 rounded text-text-muted hover:text-accent-red hover:bg-accent-red/10 transition-colors cursor-pointer"
        >
          <Trash2 size={13} />
        </span>
      )}
    </button>
  );
}

// -- MessageBubble -------------------------------------------------------------

function MessageBubble({ message }: { message: ChatMessage }) {
  const isUser = message.role === 'USER' || message.role === 'user';
  const rendered = isUser ? message.content : renderMarkdown(message.content);

  return (
    <div className={`flex ${isUser ? 'justify-end' : 'justify-start'} gap-2`}>
      {!isUser && (
        <div className="shrink-0 w-7 h-7 rounded-full bg-accent-green/10 border border-accent-green/30 flex items-center justify-center mt-0.5">
          <Bot size={14} className="text-accent-green" />
        </div>
      )}

      <div className={`max-w-[75%] flex flex-col gap-1 ${isUser ? 'items-end' : 'items-start'}`}>
        <div
          className={[
            'rounded-2xl px-4 py-3 break-words',
            isUser
              ? 'bg-accent-green/20 border border-accent-green/30 text-text-primary rounded-br-sm text-sm leading-relaxed'
              : 'bg-bg-tertiary border border-border text-text-secondary rounded-bl-sm',
          ].join(' ')}
        >
          {isUser
            ? rendered as string
            : <div className="flex flex-col gap-0.5">{rendered}</div>
          }
        </div>
        <span className="text-xs text-text-muted px-1">
          {formatTimestamp(message.created_at, 'time')}
        </span>
      </div>

      {isUser && (
        <div className="shrink-0 w-7 h-7 rounded-full bg-bg-tertiary border border-border flex items-center justify-center mt-0.5">
          <span className="text-xs font-bold text-text-secondary">U</span>
        </div>
      )}
    </div>
  );
}

// -- WelcomeScreen -------------------------------------------------------------

function WelcomeScreen({ onExampleClick }: { onExampleClick: (q: string) => void }) {
  return (
    <div className="flex flex-col items-center justify-center h-full gap-8 px-8 text-center">
      <div className="flex flex-col items-center gap-4">
        <div className="w-16 h-16 rounded-2xl bg-accent-green/10 border border-accent-green/30 flex items-center justify-center">
          <Sparkles size={28} className="text-accent-green" />
        </div>
        <div>
          <h2 className="text-xl font-bold text-text-primary">VYDRAX Intelligence</h2>
          <p className="text-sm text-text-secondary mt-1 max-w-sm">
            Your AI-powered security assistant. Ask about incidents, camera status, alert
            summaries, and response actions using natural language.
          </p>
        </div>
      </div>
      <div className="flex flex-col gap-2 w-full max-w-md">
        <p className="text-xs text-text-muted uppercase tracking-widest mb-1">Try asking</p>
        {EXAMPLE_QUERIES.map((q) => (
          <button
            key={q}
            type="button"
            onClick={() => onExampleClick(q)}
            className="text-left px-4 py-2.5 rounded-lg border border-border bg-bg-tertiary text-sm text-text-secondary hover:border-accent-green/40 hover:text-text-primary hover:bg-accent-green/5 transition-colors"
          >
            {q}
          </button>
        ))}
      </div>
    </div>
  );
}

// -- Main page ------------------------------------------------------------------

export function ChatbotPage() {
  const queryClient = useQueryClient();

  const [activeConversationId, setActiveConversationId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [inputValue, setInputValue] = useState('');
  const [isSending, setIsSending] = useState(false);

  const messagesEndRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  const { data: conversations = [], isLoading: conversationsLoading } = useQuery<Conversation[]>({
    queryKey: ['chatbot', 'conversations'],
    queryFn: () => chatbotApi.getConversations(),
    staleTime: 30_000,
  });

  useEffect(() => {
    if (!activeConversationId) { setMessages([]); return; }
    chatbotApi.getConversation(activeConversationId)
      .then((detail: ConversationDetail) => setMessages(detail.messages ?? []))
      .catch(() => setMessages([]));
  }, [activeConversationId]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, isSending]);

  const handleSelectConversation = useCallback((id: string) => setActiveConversationId(id), []);

  const handleNewChat = useCallback(() => {
    setActiveConversationId(null);
    setMessages([]);
    setInputValue('');
    setTimeout(() => inputRef.current?.focus(), 50);
  }, []);

  const handleDeleteConversation = useCallback(async (id: string) => {
    await chatbotApi.deleteConversation(id).catch(() => {});
    queryClient.invalidateQueries({ queryKey: ['chatbot', 'conversations'] });
    if (activeConversationId === id) { setActiveConversationId(null); setMessages([]); }
  }, [activeConversationId, queryClient]);

  const sendMessage = useCallback(async (text: string) => {
    const trimmed = text.trim();
    if (!trimmed || isSending) return;
    setInputValue('');
    setIsSending(true);

    const tempUser: ChatMessage = {
      id: `temp-${Date.now()}`,
      conversation_id: activeConversationId ?? '',
      role: 'USER',
      content: trimmed,
      created_at: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, tempUser]);

    try {
      const response = await chatbotApi.sendMessage({
        message: trimmed,
        conversation_id: activeConversationId ?? undefined,
      });
      const returnedId = response.conversation_id;
      if (!activeConversationId && returnedId) setActiveConversationId(returnedId);

      setMessages((prev) => [
        ...prev,
        {
          id: `assistant-${Date.now()}`,
          conversation_id: returnedId,
          role: 'ASSISTANT',
          content: response.message,
          created_at: new Date().toISOString(),
        },
      ]);
      queryClient.invalidateQueries({ queryKey: ['chatbot', 'conversations'] });
    } catch {
      setMessages((prev) => [
        ...prev,
        {
          id: `error-${Date.now()}`,
          conversation_id: activeConversationId ?? '',
          role: 'ASSISTANT',
          content: 'Sorry, I encountered an error. Please try again.',
          created_at: new Date().toISOString(),
        },
      ]);
    } finally {
      setIsSending(false);
      setTimeout(() => inputRef.current?.focus(), 50);
    }
  }, [activeConversationId, isSending, queryClient]);

  const handleSend = useCallback(() => sendMessage(inputValue), [inputValue, sendMessage]);

  const handleKeyDown = useCallback((e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); handleSend(); }
  }, [handleSend]);

  return (
    <div className="flex h-[calc(100vh-5rem)] overflow-hidden rounded-xl border border-border bg-bg-secondary">

      {/* -- Left pane ------------------------------------------------------- */}
      <aside className="shrink-0 flex flex-col border-r border-border bg-bg-primary overflow-hidden" style={{ width: '280px' }}>
        <div className="flex items-center justify-between gap-2 px-3 py-3 border-b border-border shrink-0">
          <span className="text-xs font-semibold uppercase tracking-widest text-text-muted">Conversations</span>
          <Button variant="ghost" size="sm" onClick={handleNewChat} aria-label="New chat" className="px-2 gap-1">
            <MessageSquarePlus size={14} />
            New
          </Button>
        </div>

        <div className="flex-1 overflow-y-auto px-2 py-2 space-y-1">
          {conversationsLoading && (
            <div className="flex justify-center py-6"><Spinner size="sm" label="Loading" /></div>
          )}
          {!conversationsLoading && conversations.length === 0 && (
            <p className="text-xs text-text-muted text-center py-6 px-3">
              No conversations yet. Start one by typing a message.
            </p>
          )}
          {conversations.map((conv) => (
            <ConversationItem
              key={conv.id}
              conversation={conv}
              isSelected={conv.id === activeConversationId}
              onSelect={handleSelectConversation}
              onDelete={handleDeleteConversation}
            />
          ))}
        </div>
      </aside>

      {/* -- Right pane ------------------------------------------------------ */}
      <div className="flex flex-col flex-1 overflow-hidden">
        {/* Header */}
        <div className="flex items-center gap-3 px-5 py-3 border-b border-border shrink-0">
          <div className="w-8 h-8 rounded-lg bg-accent-green/10 border border-accent-green/30 flex items-center justify-center">
            <Sparkles size={16} className="text-accent-green" />
          </div>
          <div>
            <h1 className="text-sm font-bold text-text-primary leading-tight">VYDRAX Intelligence</h1>
            <p className="text-xs text-text-muted">AI-powered security assistant</p>
          </div>
        </div>

        {/* Messages */}
        <div className="flex-1 overflow-y-auto px-5 py-5 space-y-4">
          {!activeConversationId && messages.length === 0 ? (
            <WelcomeScreen onExampleClick={sendMessage} />
          ) : (
            <>
              {messages.map((msg) => <MessageBubble key={msg.id} message={msg} />)}
              {isSending && (
                <div className="flex justify-start gap-2">
                  <div className="shrink-0 w-7 h-7 rounded-full bg-accent-green/10 border border-accent-green/30 flex items-center justify-center mt-0.5">
                    <Bot size={14} className="text-accent-green" />
                  </div>
                  <div className="rounded-2xl rounded-bl-sm border border-border bg-bg-tertiary">
                    <TypingIndicator />
                  </div>
                </div>
              )}
              <div ref={messagesEndRef} />
            </>
          )}
        </div>

        {/* Input bar */}
        <div className="shrink-0 px-5 py-3 border-t border-border bg-bg-primary">
          <div className="flex items-center gap-2">
            <div className="relative flex-1">
              <input
                ref={inputRef}
                value={inputValue}
                onChange={(e) => setInputValue(e.target.value)}
                onKeyDown={handleKeyDown}
                placeholder="Ask about incidents, cameras, alerts…"
                disabled={isSending}
                className="w-full px-4 py-2.5 text-sm rounded-lg outline-none transition-all disabled:opacity-50"
                style={{
                  backgroundColor: 'var(--color-bg-hover)',
                  border: '1px solid var(--color-border)',
                  color: 'var(--color-text-primary)',
                }}
                onFocus={(e) => { e.currentTarget.style.borderColor = 'rgba(0,255,157,0.5)'; e.currentTarget.style.boxShadow = '0 0 0 3px rgba(0,255,157,0.08)'; }}
                onBlur={(e)  => { e.currentTarget.style.borderColor = 'var(--color-border)'; e.currentTarget.style.boxShadow = 'none'; }}
                aria-label="Chat message input"
              />
            </div>
            <Button
              variant="primary"
              size="md"
              onClick={handleSend}
              disabled={!inputValue.trim() || isSending}
              loading={isSending}
              aria-label="Send message"
              className="shrink-0"
            >
              {!isSending && <Send size={14} />}
              Send
            </Button>
          </div>
          <p className="text-xs text-text-muted mt-1.5">
            Enter to send · AI outputs are decision support, not confirmed evidence.
          </p>
        </div>
      </div>
    </div>
  );
}
