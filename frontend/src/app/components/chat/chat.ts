import {
  Component, OnInit, ViewChild, ElementRef, AfterViewChecked
} from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { Router } from '@angular/router';
import { DomSanitizer, SafeHtml } from '@angular/platform-browser';

import { ApiService } from '../../services/api.service';
import { SpeechService } from '../../services/speech.service';
import { StudentService } from '../../services/student.service';
import { VoiceBtnComponent } from '../voice-btn/voice-btn';
import { ChatMessage } from '../../models/api.models';

@Component({
  selector: 'app-chat',
  standalone: true,
  imports: [CommonModule, FormsModule, VoiceBtnComponent],
  templateUrl: './chat.html',
  styleUrls: ['./chat.scss'],
})
export class ChatComponent implements OnInit, AfterViewChecked {
  @ViewChild('messagesEl') messagesEl!: ElementRef<HTMLDivElement>;
  @ViewChild('inputEl') inputEl!: ElementRef<HTMLTextAreaElement>;

  messages: ChatMessage[] = [];
  inputText = '';
  isLoading = false;
  errorMsg  = '';
  autoSpeak = false;
  selectedSubject = '';
  private shouldScrollBottom = false;

  get currentLanguage(): string { return this.studentSvc.state.language; }

  subjects = [
    { value: 'mathematics', label: '📐 Maths' },
    { value: 'physics',     label: '⚡ Physics' },
    { value: 'chemistry',   label: '🧪 Chemistry' },
    { value: 'biology',     label: '🌿 Biology' },
    { value: 'history',     label: '🏛 History' },
    { value: 'civics',      label: '🏛 Civics' },
    { value: 'programming', label: '💻 Coding' },
  ];

  quickTopics = [
    { icon: '🌿', label: 'Photosynthesis',   q: 'Explain photosynthesis step by step.' },
    { icon: '⚡', label: "Newton's Laws",    q: "Explain Newton's three laws of motion with examples." },
    { icon: '🧪', label: 'Acids & Bases',    q: 'What is the difference between acids and bases? Give examples.' },
    { icon: '🏛', label: 'French Revolution', q: 'What were the causes and effects of the French Revolution?' },
    { icon: '📐', label: 'Quadratic Eqns',   q: 'How do I solve quadratic equations using the quadratic formula?' },
    { icon: '💻', label: 'Python Basics',    q: 'Teach me Python programming basics with examples.' },
    { icon: '🇮🇳', label: 'Constitution',    q: 'What are the Fundamental Rights in the Indian Constitution?' },
  ];

  suggestions = [
    'What is photosynthesis?',
    'Explain Newton\'s First Law',
    'Tell me about the French Revolution',
    'How do I solve quadratic equations?',
    'Teach me Python basics',
  ];

  constructor(
    private api: ApiService,
    private speech: SpeechService,
    private studentSvc: StudentService,
    private router: Router,
    private sanitizer: DomSanitizer,
  ) {}

  ngOnInit(): void {}

  ngAfterViewChecked(): void {
    if (this.shouldScrollBottom) {
      this.scrollToBottom();
      this.shouldScrollBottom = false;
    }
  }

  sendMessage(): void {
    const text = this.inputText.trim();
    if (!text || this.isLoading) return;

    // Add user message to UI
    this.messages.push({
      role: 'user',
      content: text,
      timestamp: new Date(),
    });

    this.inputText = '';
    this.isLoading = true;
    this.errorMsg  = '';
    this.shouldScrollBottom = true;

    // Build conversation history (last 6 messages for context)
    const history = this.messages.slice(-7, -1).map(m => ({
      role: m.role === 'user' ? 'user' : 'assistant',
      content: m.content,
    }));

    this.api.sendMessage({
      message: text,
      student_id: this.studentSvc.state.studentId,
      language: this.currentLanguage,
      subject: this.selectedSubject || undefined,
      conversation_history: history,
    }).subscribe({
      next: res => {
        const aiMsg: ChatMessage = {
          role: 'assistant',
          content: res.response,
          timestamp: new Date(),
          sources: res.sources,
          confidence: res.confidence,
          fallbackUsed: res.fallback_used,
        };
        this.messages.push(aiMsg);
        this.isLoading = false;
        this.shouldScrollBottom = true;

        if (this.autoSpeak) {
          this.speakMessage(res.response);
        }
      },
      error: err => {
        this.isLoading = false;
        this.showError(err.message);
      },
    });
  }

  askTopic(question: string): void {
    this.inputText = question;
    this.sendMessage();
  }

  onTranscribed(text: string): void {
    this.inputText = text;
    // Auto-send after voice input
    setTimeout(() => this.sendMessage(), 200);
  }

  speakMessage(text: string): void {
    // Try backend TTS first, fall back to browser
    const langCode = this.getLangCode(this.currentLanguage);
    this.api.synthesizeSpeech(text, langCode).subscribe({
      next: blob => this.speech.playAudioBlob(blob),
      error: () => this.speech.speakText(text, langCode + '-IN'),
    });
  }

  onEnterKey(event: Event): void {
    const kbEvent = event as KeyboardEvent;
    if (!kbEvent.shiftKey) {
      event.preventDefault();
      this.sendMessage();
    }
  }

  autoResize(event: Event): void {
    const el = event.target as HTMLTextAreaElement;
    el.style.height = 'auto';
    el.style.height = Math.min(el.scrollHeight, 140) + 'px';
  }

  clearChat(): void {
    this.messages = [];
    this.errorMsg  = '';
  }

  showError(msg: string): void {
    this.errorMsg = msg;
    this.shouldScrollBottom = true;
  }

  goToQuiz(): void {
    this.router.navigate(['/quiz']);
  }

  /** Render markdown-lite: bold, code, line breaks */
  formatMessage(text: string): SafeHtml {
    let html = text
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
      .replace(/`([^`]+)`/g, '<code>$1</code>')
      .replace(/\n\n/g, '</p><p>')
      .replace(/\n/g, '<br>')
      .replace(/^\d+\.\s(.+)/gm, '<li>$1</li>');

    html = `<p>${html}</p>`;
    return this.sanitizer.bypassSecurityTrustHtml(html);
  }

  private getLangCode(language: string): string {
    const map: Record<string, string> = {
      'Hindi': 'hi', 'Tamil': 'ta', 'Bengali': 'bn',
      'Telugu': 'te', 'Marathi': 'mr', 'English': 'en',
    };
    return map[language] || 'en';
  }

  private scrollToBottom(): void {
    try {
      const el = this.messagesEl?.nativeElement;
      if (el) el.scrollTop = el.scrollHeight;
    } catch {}
  }
}
