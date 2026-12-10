import { useCallback, useState } from 'react';

const KEY = 'battleship.username';
export const MAX_NAME_LENGTH = 10;

/** Usernames are 1-10 letters or digits; the server treats them case-insensitively. */
export const isValidName = (name: string): boolean => /^[A-Za-z0-9]{1,10}$/.test(name);

export const sanitizeName = (raw: string): string =>
  raw.replace(/[^A-Za-z0-9]/g, '').slice(0, MAX_NAME_LENGTH);

function load(): string {
  try {
    return sanitizeName(localStorage.getItem(KEY) ?? '');
  } catch {
    return '';
  }
}

/** The player's chosen name, remembered in this browser. */
export function useName(): [string, (raw: string) => void] {
  const [name, setNameState] = useState<string>(load);

  const setName = useCallback((raw: string) => {
    const clean = sanitizeName(raw);
    setNameState(clean);
    try {
      localStorage.setItem(KEY, clean);
    } catch {
      // Without storage the name is simply forgotten when the page closes.
    }
  }, []);

  return [name, setName];
}
