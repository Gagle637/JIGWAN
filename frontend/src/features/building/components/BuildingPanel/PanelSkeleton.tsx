export function PanelSkeleton() {
  return (
    <div aria-busy="true" aria-label="건물 정보를 불러오고 있어요">
      <div className="jg-skel h-[18px] w-24 rounded-sm" />
      <div className="jg-skel mt-3 h-10 w-3/4 rounded-sm" />
      <div className="jg-skel mt-2 h-[22px] w-1/2 rounded-sm" />
      <div className="mt-10 grid grid-cols-3 border-t border-b border-border">
        {[0, 1, 2].map((index) => (
          <div key={index} className={index > 0 ? 'border-l border-border px-4 py-6' : 'px-4 py-6'}>
            <div className="jg-skel h-[18px] w-14 rounded-sm" />
            <div className="jg-skel mt-3 h-12 w-16 rounded-sm" />
            <div className="jg-skel mt-3 h-[18px] w-full rounded-sm" />
          </div>
        ))}
      </div>
    </div>
  );
}
