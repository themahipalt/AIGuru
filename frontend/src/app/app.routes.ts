import { Routes } from '@angular/router';

export const routes: Routes = [
  { path: '',         redirectTo: 'chat', pathMatch: 'full' },
  { path: 'chat',     loadComponent: () => import('./components/chat/chat').then(m => m.ChatComponent) },
  { path: 'quiz',     loadComponent: () => import('./components/quiz/quiz').then(m => m.QuizComponent) },
  { path: 'progress', loadComponent: () => import('./components/progress/progress').then(m => m.ProgressComponent) },
  { path: '**',       redirectTo: 'chat' },
];
