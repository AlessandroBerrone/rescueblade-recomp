import { describe, expect, it } from 'vitest';
import { createHeadlessRuntime, enterLevelGameplay } from '../../games/__tests__/helpers.ts';
import { settleCompletedMission } from '../../games/shared/copterBehaviors.ts';
import { missionTitle } from '../ConsoleMenus.ts';
import { clock, debriefButtons, missionMessage, parseDebrief } from '../DebriefScreen.ts';

describe('mission debrief', () => {
  it("reads the game's own message", () => {
    expect(parseDebrief('MISSION COMPLETE\nYES! You saved cableGuy!\nTRULY SUPERB FLYING!\nTimeBonus = 812\nNEW HI-SCORE!')).toEqual({
      complete: true,
      lines: ['YES! You saved cableGuy!', 'TRULY SUPERB FLYING!'],
      timeBonus: 812,
      record: true,
    });
    expect(parseDebrief('MISSION FAILED\nOUT OF FUEL!')).toEqual({ complete: false, lines: ['OUT OF FUEL!'], timeBonus: 0, record: false });
    expect(clock(1965)).toBe('1:05');
  });

  it('offers the next step first', () => {
    expect(debriefButtons({ complete: true, next: 'next' })).toEqual(['next', 'retry', 'menu']);
    expect(debriefButtons({ complete: true, next: null })).toEqual(['menu', 'retry']);
    expect(debriefButtons({ complete: false, next: 'next' })).toEqual(['retry', 'menu']);
  });

  it('finds the message, medal and unlocks at the end of a real mission', () => {
    const { rt, input } = createHeadlessRuntime('rescueblade');
    rt.stepTick(input.update());
    enterLevelGameplay(rt, input, 3);
    rt.globals.gLevelScoreList[0] = rt.globals.gLevelScoreList[1] = 100;
    input.keyboard.setKeyForTest('ArrowUp', true);
    for (let i = 0; i < 60; i++) rt.stepTick(input.update());
    expect(missionMessage(rt)).toBeNull();
    rt.globals.gRescueCount = 5;
    rt.stepTick(input.update());
    expect(parseDebrief(missionMessage(rt)!)).toMatchObject({ complete: true, lines: ['Great fire fighting!'] });
    expect(rt.globals.gLevelMedals[2]).toBe(3);
    settleCompletedMission(rt);
    expect(rt.globals).toMatchObject({ gLockOut: '1', gLevel: 4 });
  });

  it('names every level from its briefing', () => {
    const { rt } = createHeadlessRuntime('rescueblade');
    for (let n = 1; n <= 9; n++) expect(missionTitle(rt, n).code).toBe(`MISSION 00${n}`);
    expect(missionTitle(createHeadlessRuntime('bermuda').rt, 2).code).toBe('DAY 2');
  });
});
