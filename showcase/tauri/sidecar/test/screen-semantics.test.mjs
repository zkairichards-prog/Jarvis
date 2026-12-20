import assert from 'node:assert/strict';
import { screenMeaning } from '../screen-semantics.mjs';
for (const [text, expected] of [['Build succeeded','complete'],['Downloading 42%','progress'],['Error: build failed','error'],['Access denied','blocked'],['ordinary text','unknown'],['Finished with error','error']]) assert.equal(screenMeaning(text),expected);
console.log('screen semantics passed');
