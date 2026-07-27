export type User = {
  id: string;
  username: string;
  model: string;
  timezone: string;
  api_key_configured: boolean;
  onboarding_completed: boolean;
  created_at: string;
};

export type AuthResponse = {
  access_token: string;
  token_type: "bearer";
  expires_in: number;
  user: User;
};

export type ModelCatalogEntry = {
  id: string;
  label: string;
  description: string;
  context_window: number;
  max_output_tokens: number;
};

export type ContextMode = "auto" | "long_memory" | "cost_saver" | "custom";

export type ContextPolicy = {
  mode: ContextMode;
  summary_enabled: boolean;
  summary_trigger_tokens: number;
  summary_trigger_messages: number;
  keep_recent_messages: number;
  tool_cleanup_tokens: number;
  keep_tool_calls: number;
};

export type PromptPreset = {
  id: string;
  name: string;
  character_name: string;
  main_prompt: string;
  personality: string;
  scenario: string;
  example_dialogue: string;
  greeting: string;
  revision: number;
  is_default: boolean;
  created_at: string;
  updated_at: string;
};

export type PromptPresetInput = Omit<
  PromptPreset,
  "id" | "revision" | "is_default" | "created_at" | "updated_at"
>;

export type PromptPresetListResponse = {
  presets: PromptPreset[];
};

export type AccountSettings = {
  api_key_configured: boolean;
  model: string;
  models: ModelCatalogEntry[];
};

export type MessageRole = "user" | "assistant";
export type MessageStatus = "complete" | "streaming" | "error";

export type ChatMessage = {
  id: string;
  requestId?: string;
  role: MessageRole;
  content: string;
  status: MessageStatus;
  sequence?: number;
  createdAt?: string;
};

export type Conversation = {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
  preset_id: string | null;
  preset_name: string;
  preset_revision: number;
  character_name: string;
  greeting: string;
  context_policy: ContextPolicy;
};

export type ConversationListResponse = {
  conversations: Conversation[];
};

export type ChatHistoryResponse = {
  conversation_id: string;
  messages: Array<{
    id: string;
    role: MessageRole;
    content: string;
    sequence: number;
    created_at: string;
  }>;
  next_cursor: number | null;
};
