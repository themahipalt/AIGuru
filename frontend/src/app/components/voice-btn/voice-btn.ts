import {
  Component, Input, Output, EventEmitter, OnInit, OnDestroy
} from '@angular/core';
import { CommonModule } from '@angular/common';
import { Subscription } from 'rxjs';
import { SpeechService } from '../../services/speech.service';
import { ApiService } from '../../services/api.service';

@Component({
  selector: 'app-voice-btn',
  standalone: true,
  imports: [CommonModule],
  templateUrl: './voice-btn.html',
  styleUrls: ['./voice-btn.scss'],
})
export class VoiceBtnComponent implements OnInit, OnDestroy {
  @Input() language = 'en';
  @Input() disabled = false;
  @Output() transcribed = new EventEmitter<string>();
  @Output() error = new EventEmitter<string>();

  isRecording = false;
  isSpeaking  = false;
  micSupported = false;

  private subs = new Subscription();

  constructor(
    private speech: SpeechService,
    private api: ApiService,
  ) {}

  ngOnInit(): void {
    this.micSupported = this.speech.isMicSupported;

    this.subs.add(
      this.speech.isRecording$.subscribe(v => this.isRecording = v)
    );
    this.subs.add(
      this.speech.isSpeaking$.subscribe(v => this.isSpeaking = v)
    );
  }

  toggle(): void {
    if (this.isRecording) {
      this.speech.stopRecording();
    } else {
      // Start recording; pipe completed blob to Whisper backend
      this.speech.startRecording().subscribe(blob => {
        this.api.transcribeAudio(blob, this.language).subscribe({
          next: res => this.transcribed.emit(res.text),
          error: err => {
            // Fallback: use browser Web Speech API
            this.useBrowserSpeech();
          },
        });
      });
    }
  }

  /** Fallback STT using browser's Web Speech API */
  private useBrowserSpeech(): void {
    const SR = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SR) {
      this.error.emit('Speech recognition not available. Please type your question.');
      return;
    }
    const recognition = new SR();
    recognition.lang = this.language === 'Hindi' ? 'hi-IN' : 'en-IN';
    recognition.interimResults = false;
    recognition.onresult = (evt: any) => {
      const text = evt.results[0][0].transcript;
      this.transcribed.emit(text);
    };
    recognition.onerror = () => this.error.emit('Could not understand speech. Please try again.');
    recognition.start();
  }

  get btnTitle(): string {
    if (!this.micSupported) return 'Microphone not supported';
    if (this.isRecording) return 'Click to stop recording';
    return 'Click to speak your question';
  }

  ngOnDestroy(): void {
    this.subs.unsubscribe();
  }
}
