# `@riqtit/logo`

> The Riqtit logo as React components, plus prebuilt SVG and PNG files.

[![npm](https://img.shields.io/npm/v/@riqtit/logo?style=flat-square)](https://www.npmjs.com/package/@riqtit/logo) [![downloads](https://img.shields.io/npm/dw/@riqtit/logo?style=flat-square)](https://www.npmjs.com/package/@riqtit/logo)

This package renders the horizontal Riqtit logo (symbol and wordmark) as an inline SVG. It is used by Riqtit's layout and onboarding screens.

- `RiqtitLogo` renders the logo in a single color, red by default.
- `TaggedRiqtitLogo` renders the logo next to an optional pill-shaped tag, such as an edition name.
- `dist/logo.svg` and `dist/logo.png` are static copies of the default logo for places where React is not available.

## Installation

```sh
npm install @riqtit/logo react react-dom
```

`react` and `react-dom` are peer dependencies. The components use `useId`, so React 18 or later is required. The package ships both CommonJS and ES modules, with TypeScript declarations.

## Usage

### Plain logo

```tsx
import { RiqtitLogo } from '@riqtit/logo';

const Header = () => (
	<div style={{ width: 224 }}>
		<RiqtitLogo />
	</div>
);
```

The SVG fills its container (`width` and `height` are `100%`) and keeps its aspect ratio, so size it through the parent element. It has an accessible title, "Riqtit".

Pass `color` to change the fill:

```tsx
<RiqtitLogo color='#ffffff' />
<RiqtitLogo color='currentColor' />
```

### Logo with a tag

```tsx
import { TaggedRiqtitLogo } from '@riqtit/logo';

const Header = () => (
	<div style={{ width: 224 }}>
		<TaggedRiqtitLogo tagTitle='Enterprise' />
	</div>
);
```

The tag only renders when `tagTitle` is set. Extra props are passed to the wrapping `<div>`.

### Static files

The build also writes the default red logo to:

- `@riqtit/logo/dist/logo.svg`
- `@riqtit/logo/dist/logo.png` (1000 px wide)

These are files on disk, not URLs your app serves. With a bundler that handles asset imports, import the file to get a URL:

```tsx
import logoUrl from '@riqtit/logo/dist/logo.svg';

const Logo = () => <img src={logoUrl} alt='Riqtit' />;
```

Without one, copy the file into a directory your server publishes and point `src` at its URL there.

## API

### `RiqtitLogo`

| Prop    | Type     | Default                     | Description                   |
| ------- | -------- | --------------------------- | ----------------------------- |
| `color` | `string` | `#F5455C` (Fuselage `r400`) | Fill color of the whole logo. |

### `TaggedRiqtitLogo`

Accepts every `<div>` attribute, plus:

| Prop            | Type     | Default                     | Description                                       |
| --------------- | -------- | --------------------------- | ------------------------------------------------- |
| `tagTitle`      | `string` | —                           | Text of the tag. Without it, no tag is rendered.  |
| `tagBackground` | `string` | `#F5455C` (Fuselage `r400`) | Background color of the tag.                      |
| `color`         | `string` | Fuselage `white`            | Text color of the tag. The logo itself stays red. |

## Development

This package lives in the [Riqtit monorepo](https://github.com/officialaetherschedule/riqtit-chat/tree/develop/packages/logo). From the repository root:

```sh
yarn workspace @riqtit/logo build
yarn workspace @riqtit/logo testunit
yarn workspace @riqtit/logo typecheck
yarn workspace @riqtit/logo lint
```

`build` compiles the ES and CommonJS outputs, then renders the default logo to `dist/logo.svg` and `dist/logo.png`.

## License

MIT — see [LICENSE](https://github.com/officialaetherschedule/riqtit-chat/blob/develop/LICENSE).
