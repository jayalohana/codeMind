import { greet } from './greet';
import { Widget } from './Widget';

export function main(): string {
  return greet('CodeMind');
}

export const widget = new Widget();
