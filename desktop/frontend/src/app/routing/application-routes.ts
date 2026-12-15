import { Routes } from '@angular/router';
import { PlaceholderScreen } from '../placeholder/placeholder-screen';

export const applicationRoutes: Routes = [
  { path: '', pathMatch: 'full', component: PlaceholderScreen },
  { path: '**', redirectTo: '' },
];
