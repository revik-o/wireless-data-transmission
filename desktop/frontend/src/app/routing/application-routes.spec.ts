import { PlaceholderScreen } from '../placeholder/placeholder-screen';
import { applicationRoutes } from './application-routes';

describe('applicationRoutes', () => {
  test('the placeholder screen that stands in for Nearby is in the initial bundle', () => {
    const firstScreenRoute = applicationRoutes.find((route) => route.path === '');

    expect(firstScreenRoute?.component).toBe(PlaceholderScreen);
    expect(firstScreenRoute?.loadComponent).toBeUndefined();
    expect(firstScreenRoute?.loadChildren).toBeUndefined();
  });

  test('every other screen is lazy and an unknown address leads to the first screen', () => {
    const otherRoutes = applicationRoutes.filter((route) => route.path !== '');

    expect(otherRoutes.length).toBeGreaterThan(0);
    for (const route of otherRoutes) {
      expect(route.component).toBeUndefined();
      expect(route.redirectTo !== undefined || route.loadComponent !== undefined).toBe(true);
    }
    expect(applicationRoutes.find((route) => route.path === '**')?.redirectTo).toBe('');
  });
});
