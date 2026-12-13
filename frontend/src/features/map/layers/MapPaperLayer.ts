import Layer from 'ol/layer/Layer';

// 배경지도 CSS filter(채도·명암 조정) 위에 미색을 곱해 얹는 레이어. 필터가 걸린 요소의
// 의사 요소/자식으로 만들면 이 레이어까지 같이 탈색되므로, OL의 zIndex로만 자리를 잡는
// 별도 레이어(커스텀 render)로 분리한다 — 배경지도 바로 위, 다른 모든 레이어 아래.
const paperElement = document.createElement('div');
paperElement.className = 'map-paper-layer';

export class MapPaperLayer extends Layer {
  constructor(options: { zIndex: number }) {
    super({ zIndex: options.zIndex, render: () => paperElement });
  }
}
