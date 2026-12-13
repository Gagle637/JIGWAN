import { faNoteSticky } from '@fortawesome/free-solid-svg-icons';
import Icon from 'ol/style/Icon';

import { mapTokens } from './mapTokens';

const [iconWidth, iconHeight, , , iconPath] = faNoteSticky.icon;
const memoIconDisplayHeightPx = 16;
const memoIconColor = mapTokens.mine;

// 웹폰트를 로드하지 않고 캔버스에 그리기 위해, 이미 설치된 Font Awesome 아이콘 정의의
// SVG path를 그대로 data URL로 만들어 쓴다(이모지는 OS마다 모양이 달라 쓰지 않음).
const memoIconSvg = `<svg xmlns="http://www.w3.org/2000/svg" width="${iconWidth}" height="${iconHeight}" viewBox="0 0 ${iconWidth} ${iconHeight}"><path fill="${memoIconColor}" d="${iconPath}"/></svg>`;

export const memoIconStyle = new Icon({
  src: `data:image/svg+xml;utf8,${encodeURIComponent(memoIconSvg)}`,
  scale: memoIconDisplayHeightPx / iconHeight,
  // 'obstacle'는 항상 그리되 자리는 차지한다 — 라벨(declutter 기본값)이 아이콘과 겹치면
  // 라벨 쪽이 숨겨지게 해서 아이콘이 사라지는 일이 없게 한다.
  declutterMode: 'obstacle',
});
