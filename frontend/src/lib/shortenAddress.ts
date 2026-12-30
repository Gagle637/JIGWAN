const administrativeSuffixes = ['시', '도', '군', '구'];

export function shortenAddress(address: string): string {
  const tokens = address.trim().split(/\s+/);
  let start = 0;
  while (start < tokens.length - 1 && administrativeSuffixes.some((suffix) => tokens[start].endsWith(suffix))) {
    start += 1;
  }
  return tokens.slice(start).join(' ');
}
