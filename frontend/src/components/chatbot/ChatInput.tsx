import React, { useRef, useState } from "react";
import { ArrowUp, BookOpen, ImagePlus, Mic, MicOff, Square, X } from "lucide-react";
import type { ImageAttachmentPayload } from "../../types/assistant";

interface ChatInputProps {
  onSend: (message: string, images?: ImageAttachmentPayload[]) => void;
  onStop?: () => void;
  disabled?: boolean;
  loading?: boolean;
  maxLength?: number;
}

const PROMPT_TEMPLATES = [
  {
    category: "Market & Trends",
    items: [
      "What products are trending in India?",
      "Which products will be in demand next summer?",
      "Find suitable products for Bangalore.",
    ],
  },
  {
    category: "Sourcing, Marketing & ROI",
    items: [
      "Find wholesale suppliers for insulated water bottles.",
      "Create a marketing plan for organic products.",
      "Create a complete business plan with ₹2 lakh investment.",
    ],
  },
  {
    category: "Internal DB & ML Forecasts",
    items: [
      "Analyze my business sales and inventory risk matrix.",
      "Predict next month's demand for rice.",
      "How can I reduce inventory expenses?",
    ],
  },
];

export const ChatInput: React.FC<ChatInputProps> = ({
  onSend,
  onStop,
  disabled = false,
  loading = false,
  maxLength = 2000,
}) => {
  const [value, setValue] = useState("");
  const [attachments, setAttachments] = useState<ImageAttachmentPayload[]>([]);
  const [showTemplates, setShowTemplates] = useState(false);
  const [listening, setListening] = useState(false);
  const [validationError, setValidationError] = useState<string | null>(null);
  const textareaRef = useRef<HTMLTextAreaElement | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const recognitionRef = useRef<any>(null);

  const trimmed = value.trim();
  const isOverLimit = value.length > maxLength;
  const canSend = (trimmed.length > 0 || attachments.length > 0) && !isOverLimit && !disabled && !loading;

  const processImageFile = async (file: File) => {
    if (!file.type.startsWith("image/")) {
      setValidationError("Please attach an image file (PNG, JPG, WEBP, or GIF).");
      return;
    }
    if (file.size > 6 * 1024 * 1024) {
      setValidationError("Image size must be under 6 MB.");
      return;
    }
    try {
      const dataUrl = await new Promise<string>((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve(String(reader.result || ""));
        reader.onerror = () => reject(new Error("Failed to read image"));
        reader.readAsDataURL(file);
      });

      // Downscale high-res photos cleanly on Canvas so upload & multimodal API stay fast
      const resizedUrl = await new Promise<string>((resolve) => {
        const img = new Image();
        img.onload = () => {
          const maxDim = 1024;
          let { width, height } = img;
          if (width <= maxDim && height <= maxDim && file.size <= 450_000) {
            resolve(dataUrl);
            return;
          }
          const scale = Math.min(1, maxDim / Math.max(width, height));
          const canvas = document.createElement("canvas");
          canvas.width = Math.max(1, Math.round(width * scale));
          canvas.height = Math.max(1, Math.round(height * scale));
          const ctx = canvas.getContext("2d");
          if (!ctx) {
            resolve(dataUrl);
            return;
          }
          ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
          resolve(canvas.toDataURL("image/jpeg", 0.85));
        };
        img.onerror = () => resolve(dataUrl);
        img.src = dataUrl;
      });

      const match = resizedUrl.match(/^data:(image\/[a-zA-Z0-9.+-]+);base64,(.+)$/);
      if (!match) return;
      const mime = (
        ["image/png", "image/jpeg", "image/webp", "image/gif"].includes(match[1])
          ? match[1]
          : "image/jpeg"
      ) as ImageAttachmentPayload["mime_type"];

      setAttachments((prev) => [
        ...prev.slice(0, 2),
        {
          data_base64: match[2],
          mime_type: mime,
          filename: file.name,
          preview_url: resizedUrl,
        },
      ]);
      setValidationError(null);
    } catch {
      setValidationError("Could not process attached image.");
    }
  };

  const handleFilePick = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(e.target.files || []);
    for (const f of files.slice(0, 3)) {
      await processImageFile(f);
    }
    e.target.value = "";
  };

  const handlePaste = async (e: React.ClipboardEvent<HTMLTextAreaElement>) => {
    const items = Array.from(e.clipboardData?.items || []);
    for (const item of items) {
      if (item.type.startsWith("image/")) {
        const f = item.getAsFile();
        if (f) {
          e.preventDefault();
          await processImageFile(f);
        }
      }
    }
  };

  const speechSupported =
    typeof window !== "undefined" &&
    Boolean((window as any).SpeechRecognition || (window as any).webkitSpeechRecognition);

  const adjustHeight = () => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 160)}px`;
  };

  const handleSubmit = () => {
    if (loading) return;
    if (!trimmed && attachments.length === 0) {
      setValidationError("Please enter a question or attach an image before sending.");
      return;
    }
    if (isOverLimit) {
      setValidationError(`Message cannot exceed ${maxLength} characters.`);
      return;
    }
    setValidationError(null);
    onSend(trimmed, attachments.length > 0 ? attachments : undefined);
    setValue("");
    setAttachments([]);
    setShowTemplates(false);
    if (textareaRef.current) {
      textareaRef.current.style.height = "auto";
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSubmit();
    }
  };

  const toggleVoice = () => {
    if (listening && recognitionRef.current) {
      recognitionRef.current.stop();
      setListening(false);
      return;
    }
    const SpeechRec = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SpeechRec) return;
    const rec = new SpeechRec();
    rec.lang = "en-US";
    rec.interimResults = false;
    rec.maxAlternatives = 1;
    rec.onresult = (event: any) => {
      const transcript = event.results?.[0]?.[0]?.transcript || "";
      if (transcript) {
        setValue((prev) => (prev ? `${prev} ${transcript}` : transcript));
        setValidationError(null);
      }
      setListening(false);
    };
    rec.onerror = () => setListening(false);
    rec.onend = () => setListening(false);
    recognitionRef.current = rec;
    setListening(true);
    rec.start();
  };

  return (
    <div className="relative border-t border-slate-800/80 bg-navy-950/90 px-4 py-3 backdrop-blur-md">
      <div className="mx-auto max-w-4xl">
        {/* Prompt Templates Drawer */}
        {showTemplates && (
          <div className="mb-3 rounded-2xl border border-slate-800 bg-navy-900/95 p-4 shadow-2xl">
            <div className="mb-3 flex items-center justify-between">
              <span className="text-xs font-semibold text-blue-300">
                Example Prompt Library
              </span>
              <button
                type="button"
                onClick={() => setShowTemplates(false)}
                className="rounded-lg p-1 text-slate-400 hover:bg-slate-800 hover:text-white"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            </div>
            <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
              {PROMPT_TEMPLATES.map((group) => (
                <div key={group.category} className="space-y-1.5">
                  <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                    {group.category}
                  </div>
                  {group.items.map((prompt) => (
                    <button
                      key={prompt}
                      type="button"
                      onClick={() => {
                        setShowTemplates(false);
                        onSend(prompt);
                      }}
                      className="block w-full rounded-xl border border-slate-800 bg-navy-950/80 px-2.5 py-2 text-left text-xs text-slate-300 transition hover:border-blue-500/50 hover:text-white"
                    >
                      {prompt}
                    </button>
                  ))}
                </div>
              ))}
            </div>
          </div>
        )}

        {attachments.length > 0 && (
          <div className="mb-2.5 flex flex-wrap gap-2">
            {attachments.map((att, idx) => (
              <div
                key={`${att.filename}-${idx}`}
                className="group relative flex items-center gap-2 rounded-xl border border-blue-500/40 bg-navy-900/90 p-1.5 pr-7 shadow-md"
              >
                <img
                  src={att.preview_url}
                  alt={att.filename || "Uploaded preview"}
                  className="h-12 w-12 rounded-lg object-cover"
                />
                <div className="max-w-[130px] text-[11px]">
                  <div className="truncate font-medium text-slate-200">{att.filename || "Image"}</div>
                  <div className="text-[10px] text-blue-300">Ready for AI analysis</div>
                </div>
                <button
                  type="button"
                  onClick={() => setAttachments((prev) => prev.filter((_, i) => i !== idx))}
                  className="absolute right-1.5 top-1.5 rounded-full bg-slate-800/90 p-1 text-slate-300 hover:bg-rose-500/30 hover:text-rose-200"
                  title="Remove image"
                >
                  <X className="h-3 w-3" />
                </button>
              </div>
            ))}
          </div>
        )}

        <input
          ref={fileInputRef}
          type="file"
          accept="image/png,image/jpeg,image/webp,image/gif"
          multiple
          onChange={handleFilePick}
          className="hidden"
        />

        <div
          onDragOver={(e) => e.preventDefault()}
          onDrop={async (e) => {
            e.preventDefault();
            const files = Array.from(e.dataTransfer.files || []);
            for (const f of files.slice(0, 3)) {
              await processImageFile(f);
            }
          }}
          className={`flex items-end gap-2 rounded-2xl border bg-navy-900/95 p-2 shadow-xl shadow-black/30 backdrop-blur-md transition focus-within:ring-1 ${
            isOverLimit || validationError
              ? "border-rose-500/60 focus-within:border-rose-500 focus-within:ring-rose-500/30"
              : "border-slate-700/80 focus-within:border-blue-500/70 focus-within:shadow-blue-500/10 focus-within:ring-blue-500/30"
          }`}
        >
          <button
            type="button"
            onClick={() => fileInputRef.current?.click()}
            disabled={disabled || loading || attachments.length >= 3}
            className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-slate-800 bg-navy-950/70 text-slate-300 transition hover:border-blue-500/50 hover:text-blue-300 disabled:opacity-50"
            title="Attach product or invoice image"
          >
            <ImagePlus className="h-4 w-4" />
          </button>

          <button
            type="button"
            onClick={() => setShowTemplates((prev) => !prev)}
            disabled={disabled || loading}
            className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border transition ${
              showTemplates
                ? "border-blue-500/60 bg-blue-500/20 text-blue-300"
                : "border-slate-800 bg-navy-950/70 text-slate-400 hover:text-white"
            } disabled:opacity-50`}
            title="Prompt library"
          >
            <BookOpen className="h-4 w-4" />
          </button>

          <textarea
            ref={textareaRef}
            rows={1}
            value={value}
            disabled={disabled || loading}
            maxLength={maxLength + 100}
            onChange={(e) => {
              setValue(e.target.value);
              if (validationError) setValidationError(null);
              adjustHeight();
            }}
            onPaste={handlePaste}
            onKeyDown={handleKeyDown}
            placeholder="Ask anything or upload/paste a product image for instant analysis..."
            className="max-h-40 min-h-[40px] flex-1 resize-none bg-transparent px-2 py-2 text-sm text-slate-100 placeholder-slate-500 focus:outline-none disabled:cursor-not-allowed disabled:opacity-60"
          />

          {speechSupported && (
            <button
              type="button"
              onClick={toggleVoice}
              disabled={disabled || loading}
              className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border transition ${
                listening
                  ? "animate-pulse border-rose-500/70 bg-rose-500/20 text-rose-300"
                  : "border-slate-800 bg-navy-950/70 text-slate-400 hover:text-white"
              } disabled:opacity-50`}
              title={listening ? "Stop listening" : "Voice input"}
            >
              {listening ? <MicOff className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
            </button>
          )}

          {loading && onStop ? (
            <button
              type="button"
              onClick={onStop}
              aria-label="Stop generation"
              title="Stop generation"
              className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-rose-500/50 bg-rose-500/20 text-rose-200 transition hover:bg-rose-500/30"
            >
              <Square className="h-4 w-4 fill-current" />
            </button>
          ) : (
            <button
              type="button"
              onClick={handleSubmit}
              disabled={!canSend}
              aria-label="Send message"
              className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-blue-600 to-violet-600 text-white shadow-md shadow-blue-600/20 transition hover:brightness-110 disabled:cursor-not-allowed disabled:opacity-40"
            >
              <ArrowUp className="h-4 w-4" />
            </button>
          )}
        </div>

        <div className="mt-1.5 flex items-center justify-between px-1 text-[11px] text-slate-500">
          <span className={validationError ? "text-rose-400" : ""}>
            {validationError || "Enter to send • Shift + Enter for new line"}
          </span>
          <span className={isOverLimit ? "font-medium text-rose-400" : ""}>
            {value.length} / {maxLength}
          </span>
        </div>
      </div>
    </div>
  );
};
