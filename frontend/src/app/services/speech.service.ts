/**
 * SpeechService — Browser-side voice recording + Web Speech API fallback
 *
 * Strategy:
 * 1. Record audio via MediaRecorder → send to Whisper backend (best quality)
 * 2. Fallback: Web Speech API (browser built-in, requires internet on Chrome)
 * 3. TTS: Play WAV from backend OR use browser SpeechSynthesis as fallback
 */
import { Injectable, NgZone } from '@angular/core';
import { Observable, Subject, BehaviorSubject } from 'rxjs';

@Injectable({ providedIn: 'root' })
export class SpeechService {
  private mediaRecorder: MediaRecorder | null = null;
  private audioChunks: Blob[] = [];
  private stream: MediaStream | null = null;

  isRecording$ = new BehaviorSubject<boolean>(false);
  isSpeaking$  = new BehaviorSubject<boolean>(false);

  // Emits recorded Blob when recording stops
  private recordingComplete$ = new Subject<Blob>();

  constructor(private ngZone: NgZone) {}

  /** Start microphone recording. Returns observable that emits the audio Blob on stop. */
  startRecording(): Observable<Blob> {
    this.audioChunks = [];

    navigator.mediaDevices.getUserMedia({ audio: true }).then(stream => {
      this.stream = stream;

      // Prefer webm/opus for size; fallback to audio/ogg
      const mimeType = MediaRecorder.isTypeSupported('audio/webm;codecs=opus')
        ? 'audio/webm;codecs=opus'
        : 'audio/ogg;codecs=opus';

      this.mediaRecorder = new MediaRecorder(stream, { mimeType });

      this.mediaRecorder.ondataavailable = e => {
        if (e.data.size > 0) this.audioChunks.push(e.data);
      };

      this.mediaRecorder.onstop = () => {
        const blob = new Blob(this.audioChunks, { type: mimeType });
        this.ngZone.run(() => {
          this.isRecording$.next(false);
          this.recordingComplete$.next(blob);
        });
        // Release microphone
        this.stream?.getTracks().forEach(t => t.stop());
      };

      this.mediaRecorder.start(250); // Collect in 250ms chunks
      this.ngZone.run(() => this.isRecording$.next(true));
    }).catch(err => {
      console.error('Microphone access denied:', err);
      this.ngZone.run(() => this.isRecording$.next(false));
    });

    return this.recordingComplete$.asObservable();
  }

  stopRecording(): void {
    if (this.mediaRecorder?.state === 'recording') {
      this.mediaRecorder.stop();
    }
  }

  /** Play audio blob (WAV from TTS backend) */
  playAudioBlob(blob: Blob): void {
    const url = URL.createObjectURL(blob);
    const audio = new Audio(url);
    this.isSpeaking$.next(true);
    audio.onended = () => {
      this.isSpeaking$.next(false);
      URL.revokeObjectURL(url);
    };
    audio.play().catch(err => {
      console.warn('Audio playback failed:', err);
      this.isSpeaking$.next(false);
    });
  }

  /** Browser SpeechSynthesis fallback TTS (works offline on most browsers) */
  speakText(text: string, lang = 'en-IN'): void {
    if (!window.speechSynthesis) return;
    window.speechSynthesis.cancel(); // Stop any current speech

    // Chunk text for long responses (browser limit ~250 chars per utterance)
    const chunks = this.chunkText(text, 200);
    let index = 0;

    const speakNext = () => {
      if (index >= chunks.length) {
        this.ngZone.run(() => this.isSpeaking$.next(false));
        return;
      }
      const utter = new SpeechSynthesisUtterance(chunks[index++]);
      utter.lang = lang;
      utter.rate = 0.9;
      utter.pitch = 1.0;
      utter.volume = 1.0;
      utter.onend = speakNext;
      window.speechSynthesis.speak(utter);
    };

    this.isSpeaking$.next(true);
    speakNext();
  }

  stopSpeaking(): void {
    window.speechSynthesis?.cancel();
    this.isSpeaking$.next(false);
  }

  get isMicSupported(): boolean {
    return !!(navigator.mediaDevices?.getUserMedia);
  }

  private chunkText(text: string, size: number): string[] {
    const words = text.split(' ');
    const chunks: string[] = [];
    let current = '';
    for (const word of words) {
      if ((current + word).length > size) {
        if (current) chunks.push(current.trim());
        current = word + ' ';
      } else {
        current += word + ' ';
      }
    }
    if (current.trim()) chunks.push(current.trim());
    return chunks;
  }
}
