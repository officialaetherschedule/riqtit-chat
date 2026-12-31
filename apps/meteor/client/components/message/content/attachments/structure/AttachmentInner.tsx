import { Box } from '@riqtit/fuselage';
import type { ComponentPropsWithoutRef } from 'react';

export type AttachmentInnerProps = ComponentPropsWithoutRef<typeof Box>;

const AttachmentInner = (props: AttachmentInnerProps) => <Box {...props} />;

export default AttachmentInner;
