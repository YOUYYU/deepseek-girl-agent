import { Send, Settings } from "lucide-react";
import { useState } from "react";
import { AvatarCanvas } from "./components/AvatarCanvas";

const starterPrompts = [
  "Tell me a whale fact",
  "What is the weather?",
  "Search today's news",
];

export default function App() {
  const [message, setMessage] = useState("");
  const [speaking, setSpeaking] = useState(false);

  const submit = () => {
    if (!message.trim()) return;
    setSpeaking(true);
    window.setTimeout(() => setSpeaking(false), 900);
    setMessage("");
  };

  return (
    <main className="app-shell">
      <header className="topbar">
        <div className="brand-mark">
          <span className="brand-dot" aria-hidden="true" />
          <span>Whale Girl Agent</span>
        </div>
        <div className="status-pill">
          <span className="status-dot" /> Technical demo
        </div>
      </header>

      <section className="workspace">
        <div className="avatar-panel">
          <div className="eyebrow">FICTIONAL CHARACTER / OCEAN DESK</div>
          <div className="avatar-stage">
            <AvatarCanvas speaking={speaking} />
          </div>
          <div className="character-note">
            <strong>Whale Girl</strong>
            <span>
              A fictional assistant with a slightly abstract personality.
            </span>
          </div>
        </div>

        <div className="chat-panel">
          <div className="chat-header">
            <div>
              <div className="eyebrow">SINGLE CONVERSATION</div>
              <h1>Ask the ocean desk</h1>
            </div>
            <button
              className="icon-button"
              type="button"
              aria-label="Open settings"
              title="Settings"
            >
              <Settings aria-hidden="true" size={17} />
            </button>
          </div>
          <div className="speech-bubble" aria-live="polite">
            <span className="bubble-tail" />
            {speaking
              ? "One moment... I am checking the currents."
              : "Hello. Bring me a question, and I will follow the trail."}
          </div>
          <div className="prompt-row">
            {starterPrompts.map((prompt) => (
              <button
                key={prompt}
                type="button"
                className="prompt-chip"
                onClick={() => setMessage(prompt)}
              >
                {prompt}
              </button>
            ))}
          </div>
          <div className="composer">
            <textarea
              value={message}
              onChange={(event) => setMessage(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter" && !event.shiftKey) {
                  event.preventDefault();
                  submit();
                }
              }}
              placeholder="Write a message..."
              aria-label="Message"
              rows={3}
            />
            <button
              type="button"
              className="send-button"
              onClick={submit}
              aria-label="Send message"
              title="Send message"
            >
              <Send aria-hidden="true" size={18} />
            </button>
          </div>
          <p className="disclaimer">
            The character is fictional and unrelated to any real person.
          </p>
        </div>
      </section>
    </main>
  );
}
