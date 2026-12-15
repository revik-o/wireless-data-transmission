export function createSplashElements(): () => void {
  const splashElement = document.createElement('div');
  splashElement.id = 'startup-splash';
  const statusElement = document.createElement('p');
  statusElement.id = 'startup-splash-status';
  splashElement.appendChild(statusElement);
  document.body.appendChild(splashElement);
  return () => splashElement.remove();
}
