import '@tanstack/react-query';

declare module '@tanstack/react-query' {
  interface Register {
    queryMeta: { blocking?: boolean; scope?: 'user' };
    mutationMeta: { blocking?: boolean };
  }
}
