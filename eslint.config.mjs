import next from 'eslint-config-next/core-web-vitals'
import nextTs from 'eslint-config-next/typescript'

const config = [
    ...next,
    ...nextTs,
    {
        // generated, vendored or not part of the app: the browser modules in public/js are plain
        // JavaScript served as they are, and the Python/Blender tooling isn't linted here
        ignores: ['.next/**', 'node_modules/**', 'public/**', 'dist/**', 'tools/**', 'blender/**', 'design/**', 'src/site/generated/**', 'next-env.d.ts'],
    },
]

export default config
