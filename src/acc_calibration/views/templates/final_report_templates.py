from typing import Dict, Any


def render_final_report(
    offsets: Dict[str, float],
    scale_ranges: Dict[str, float],
    scale_factors: Dict[str, float],
    timestamp: str,
    lp: Dict[str, str],
) -> str:
    """Формирует финальный HTML-отчет калибровочных коэффициентов."""
    return f"""
    <div style='font-family: "Courier New"; font-size: 10pt; line-height: 1.35;'>
      <b>{lp['header']}</b><br>
      ==================================================================
      <table style='border: none; margin: 0; width: 100%;'>
        <tr>
          <td style='vertical-align: top; width: 50%;'>
            <b>{lp['offset']}</b><br>
            &bull; Offset X: {offsets['X']:.6f}<br>
            &bull; Offset Y: {offsets['Y']:.6f}<br>
            &bull; Offset Z: {offsets['Z']:.6f}
          </td>
          <td style='vertical-align: top; width: 50%;'>
            <b>{lp['ranges']}</b><br>
            &bull; Scale X: {scale_ranges['X']:.6f}<br>
            &bull; Scale Y: {scale_ranges['Y']:.6f}<br>
            &bull; Scale Z: {scale_ranges['Z']:.6f}
          </td>
        </tr>
      </table>
      <table style='border: none; margin: 15px 0 0 0; width: 100%;'>
        <tr>
          <td style='vertical-align: top; width: 100%;'>
            <b>📍 SCALE FACTORS:</b><br>
            &bull; Factor X: {scale_factors['X']:.6f}<br>
            &bull; Factor Y: {scale_factors['Y']:.6f}<br>
            &bull; Factor Z: {scale_factors['Z']:.6f}
          </td>
        </tr>
      </table>
      ==================================================================<br>
      🕒 {lp['time']} {timestamp}
    </div>
    """
