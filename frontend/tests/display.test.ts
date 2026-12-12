import {expect,it} from 'vitest';
import {displayTrace} from '../src/services/display';

it('masks personal paths while preserving the real regression values',()=>{
 const trace='File "C:\\Users\\reviewer\\Temp\\test_semantics.py", line 5\nAssertionError: -2.5 != -3';
 expect(displayTrace(trace)).toBe('File "%USERPROFILE%\\Temp\\test_semantics.py", line 5\nAssertionError: -2.5 != -3');
});

it('also masks escaped paths inside event JSON without changing verdicts',()=>{
 const event=JSON.stringify({path:'C:\\Users\\reviewer\\test.py',verdict:'FAILED',tests_run:3});
 const output=displayTrace(event);
 expect(output).not.toContain('reviewer');
 expect(output).toContain('FAILED');
 expect(output).toContain('"tests_run":3');
});
