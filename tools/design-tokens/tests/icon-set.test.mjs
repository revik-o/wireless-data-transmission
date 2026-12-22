import assert from 'node:assert/strict';
import {
  cpSync,
  mkdirSync,
  mkdtempSync,
  readdirSync,
  readFileSync,
  rmSync,
  writeFileSync,
} from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test } from 'node:test';
import { renderVectorDrawable, toDrawableName } from '../src/formats/android-icon-drawables.mjs';
import { renderIconPaths } from '../src/formats/angular-icon-paths.mjs';
import { renderIconAccessor } from '../src/formats/kotlin-icon-accessor.mjs';
import { removeStaleDrawables } from '../src/icons/generate-icons.mjs';
import {
  buildIconFiles,
  drawableDirectory,
  iconSourceDirectory,
} from '../src/icons/icon-output-targets.mjs';
import { parseIconSvg } from '../src/icons/parse-icon-svg.mjs';
import { readIconSet } from '../src/icons/read-icon-set.mjs';
import { repositoryRoot } from '../src/output-targets.mjs';

const EXPECTED_ICON_COUNT = 75;
const validSvg =
  '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M7 18L17 8"/></svg>';
const icons = readIconSet(iconSourceDirectory);

function replaceInValidSvg(from, to) {
  assert.ok(validSvg.includes(from));
  return validSvg.replace(from, to);
}

function useScratchDirectory(action) {
  const scratchDirectory = mkdtempSync(join(tmpdir(), 'wdt-icon-set-'));
  try {
    action(scratchDirectory);
  } finally {
    rmSync(scratchDirectory, { recursive: true, force: true });
  }
}

test('reads every svg of the design folder', () => {
  const svgCount = readdirSync(iconSourceDirectory).filter((name) => name.endsWith('.svg')).length;

  assert.equal(icons.length, EXPECTED_ICON_COUNT);
  assert.equal(svgCount, EXPECTED_ICON_COUNT);
});

test('generates one drawable, one accessor member and one path entry per icon', () => {
  const files = buildIconFiles(icons);
  const drawables = files.filter((file) => /\/drawable\/icon_[a-z_]+\.xml$/.test(file.path));
  const accessor = files.find((file) => file.path.endsWith('WdtIcons.kt')).content;
  const iconPaths = files.find((file) => file.path.endsWith('icon-paths.ts')).content;

  assert.equal(drawables.length, EXPECTED_ICON_COUNT);
  assert.equal(accessor.match(/^ {4}val /gm).length, EXPECTED_ICON_COUNT);
  assert.equal(iconPaths.match(/^ {2}'[a-z-]+': 'M/gm).length, EXPECTED_ICON_COUNT);
});

test('two generations give identical files', () => {
  assert.deepEqual(buildIconFiles(readIconSet(iconSourceDirectory)), buildIconFiles(icons));
});

test('names follow the full-word convention of each platform', () => {
  const arrowLeft = icons.find((icon) => icon.fileName === 'arrow-left');

  assert.equal(toDrawableName(arrowLeft), 'icon_arrow_left');
  assert.match(renderIconAccessor(icons), /val arrowLeft: Int = R\.drawable\.icon_arrow_left$/m);
  assert.match(renderIconAccessor(icons), /val `package`: Int = R\.drawable\.icon_package$/m);
  assert.equal(toDrawableName(icons.find((icon) => icon.fileName === 'sync')), 'icon_synchronize');
  assert.match(renderIconAccessor(icons), /val synchronize: Int = R\.drawable\.icon_synchronize$/m);
  assert.match(renderIconPaths(icons), /^ {2}'sync': 'M/m);
  assert.match(renderIconPaths(icons), /^ {2}'arrow-left':/m);
  assert.match(renderIconPaths(icons), /^ {2}'send': 'M/m);
});

test('every vector drawable has a solid stroke, a 24 dp size and no fill', () => {
  for (const icon of icons) {
    const drawable = renderVectorDrawable(icon);

    assert.match(drawable, /android:width="24dp"/, icon.fileName);
    assert.match(drawable, /android:height="24dp"/, icon.fileName);
    assert.match(drawable, /android:viewportWidth="24"/, icon.fileName);
    assert.match(drawable, /android:viewportHeight="24"/, icon.fileName);
    assert.ok(drawable.includes(`android:pathData="${icon.pathData}"`), icon.fileName);
    assert.match(drawable, /android:strokeColor="#FFFFFFFF"/, icon.fileName);
    assert.match(drawable, /android:strokeWidth="1.75"/, icon.fileName);
    assert.match(drawable, /android:strokeLineCap="round"/, icon.fileName);
    assert.match(drawable, /android:strokeLineJoin="round"/, icon.fileName);
    assert.doesNotMatch(drawable, /fillColor/, icon.fileName);
    assert.doesNotMatch(drawable, /<!--/, icon.fileName);
  }
});

test('the Angular path data of every icon is the d attribute of its svg', () => {
  const iconPaths = renderIconPaths(icons);

  for (const icon of icons) {
    const svg = readFileSync(`${iconSourceDirectory}${icon.fileName}.svg`, 'utf8');
    const pathData = /<path d="([^"]+)"/.exec(svg)[1];

    assert.ok(iconPaths.includes(`'${pathData}',`), icon.fileName);
  }
});

test('the keep rule covers only the icon drawables', () => {
  const keepRules = buildIconFiles(icons).find((file) =>
    file.path.endsWith('design_resources_icons.xml'),
  );

  assert.match(keepRules.content, /tools:keep="@drawable\/icon_\*"/);
});

test('rejects a viewBox other than 0 0 24 24 and names the file', () => {
  assert.throws(
    () => parseIconSvg('wide', replaceInValidSvg('viewBox="0 0 24 24"', 'viewBox="0 0 32 32"')),
    /wide\.svg: expected viewBox="0 0 24 24"/,
  );
});

test('rejects a stroke width, a line cap, a line join and a color that differ from the design rule', () => {
  for (const [from, to] of [
    ['stroke-width="1.75"', 'stroke-width="2"'],
    ['stroke-linecap="round"', 'stroke-linecap="butt"'],
    ['stroke-linejoin="round"', 'stroke-linejoin="miter"'],
    ['stroke="currentColor"', 'stroke="#ffffff"'],
  ]) {
    assert.throws(() => parseIconSvg('bad', replaceInValidSvg(from, to)), /bad\.svg: expected/);
  }
});

test('rejects elements other than one path, comments and extra attributes', () => {
  assert.throws(
    () => parseIconSvg('circle', replaceInValidSvg('<path d="M7 18L17 8"/>', '<circle r="2"/>')),
    /circle\.svg: only one svg element/,
  );
  assert.throws(
    () => parseIconSvg('comment', `<!-- note -->${validSvg}`),
    /comment\.svg: comments are not allowed/,
  );
  assert.throws(
    () => parseIconSvg('fill', replaceInValidSvg('<path d=', '<path fill="red" d=')),
    /fill\.svg: the path element has the attribute fill/,
  );
  assert.throws(
    () => parseIconSvg('extra', replaceInValidSvg('<svg ', '<svg id="x" ')),
    /extra\.svg: the svg element has the attribute id/,
  );
});

test('rejects path data that is not plain commands and numbers, and bad file names', () => {
  assert.throws(
    () => parseIconSvg('script', replaceInValidSvg('M7 18L17 8', 'M7 18"><script')),
    /script\.svg/,
  );
  assert.throws(() => parseIconSvg('Bad_Name', validSvg), /file name must be lowercase words/);
});

test('rejects single-quoted attribute values', () => {
  assert.throws(
    () => parseIconSvg('quoted', replaceInValidSvg('<path d=', "<path fill='red' d=")),
    /quoted\.svg: the path element has attribute text that is not name="value"/,
  );
});

test('rejects a single-quoted event handler on the svg element', () => {
  assert.throws(
    () => parseIconSvg('handler', replaceInValidSvg('<svg ', "<svg onload='x' ")),
    /handler\.svg: the svg element has attribute text that is not name="value"/,
  );
});

test('rejects an unquoted attribute value', () => {
  assert.throws(
    () => parseIconSvg('unquoted', replaceInValidSvg('<path d=', '<path fill=red d=')),
    /unquoted\.svg: the path element has attribute text that is not name="value"/,
  );
});

test('rejects a repeated attribute name', () => {
  assert.throws(
    () => parseIconSvg('repeated', replaceInValidSvg('d="M7 18L17 8"', 'd="M7 18L17 8" d="M1 1"')),
    /repeated\.svg: the path element repeats the attribute d/,
  );
  assert.throws(
    () => parseIconSvg('twice', replaceInValidSvg('<svg ', '<svg width="24" ')),
    /twice\.svg: the svg element repeats the attribute width/,
  );
});

test('rejects text between or around the elements', () => {
  assert.throws(
    () => parseIconSvg('junk', replaceInValidSvg('<path ', 'junk<path ')),
    /junk\.svg: text outside the elements is not allowed: junk/,
  );
  assert.throws(
    () => parseIconSvg('trailing', `${validSvg}trailing`),
    /trailing\.svg: text outside the elements is not allowed: trailing/,
  );
});

test('rejects an empty or whitespace-only path data', () => {
  assert.throws(
    () => parseIconSvg('empty', replaceInValidSvg('d="M7 18L17 8"', 'd=""')),
    /empty\.svg: the path element needs a d attribute/,
  );
  assert.throws(
    () => parseIconSvg('blank', replaceInValidSvg('d="M7 18L17 8"', 'd="   "')),
    /blank\.svg: the path element needs a d attribute/,
  );
});

test('the generation removes a stale icon drawable and keeps a drawable that is not an icon', () => {
  useScratchDirectory((scratchDirectory) => {
    const directory = join(scratchDirectory, drawableDirectory);
    mkdirSync(directory, { recursive: true });
    writeFileSync(join(directory, 'icon_old.xml'), '<vector />');
    writeFileSync(join(directory, 'launcher_background.xml'), '<shape />');
    writeFileSync(join(directory, 'icon_send.xml'), '<vector />');
    const files = buildIconFiles(icons);

    removeStaleDrawables(`${scratchDirectory}/`, files);

    assert.deepEqual(readdirSync(directory).sort(), ['icon_send.xml', 'launcher_background.xml']);
  });
});

test('generation fails with the file name when one svg of the folder breaks a rule', () => {
  useScratchDirectory((scratchDirectory) => {
    writeFileSync(join(scratchDirectory, 'good.svg'), validSvg);
    writeFileSync(
      join(scratchDirectory, 'broken.svg'),
      replaceInValidSvg('width="24" ', 'width="20" '),
    );

    assert.throws(() => readIconSet(scratchDirectory), /broken\.svg/);
  });
});

test('a changed svg changes only its drawable and the Angular path file', () => {
  useScratchDirectory((scratchDirectory) => {
    cpSync(iconSourceDirectory, scratchDirectory, { recursive: true });
    const sendPath = join(scratchDirectory, 'send.svg');
    writeFileSync(sendPath, readFileSync(sendPath, 'utf8').replace('M7 18L17 8', 'M7 17L17 8'));

    const committed = buildIconFiles(icons);
    const changed = buildIconFiles(readIconSet(scratchDirectory));
    const differingPaths = changed
      .filter((file, index) => file.content !== committed[index].content)
      .map((file) => file.path.split('/').pop());

    assert.deepEqual(differingPaths, ['icon_send.xml', 'icon-paths.ts']);
  });
});

test('the generated drawables are the ones committed in the Android resource module', () => {
  for (const file of buildIconFiles(icons).filter((entry) => entry.path.endsWith('.xml'))) {
    assert.equal(readFileSync(`${repositoryRoot}${file.path}`, 'utf8'), file.content, file.path);
  }
});
