// 백엔드 favorites/colors.py와 같은 값이어야 함
export const favoritePaletteColors = [
  { value: '#4f6d8a', name: '청색' },
  { value: '#b4584a', name: '적색' },
  { value: '#c9a447', name: '황색' },
  { value: '#ece8df', name: '백색' },
  { value: '#4a4540', name: '흑색' },
  { value: '#6e8b5e', name: '녹색' },
  { value: '#c98a8f', name: '홍색' },
  { value: '#7e6a8c', name: '자색' },
] as const;

export function favoriteColorName(value: string): string | undefined {
  return favoritePaletteColors.find((color) => color.value === value)?.name;
}
