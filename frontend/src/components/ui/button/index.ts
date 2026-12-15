import { cva, type VariantProps } from 'class-variance-authority'
export { default as Button } from './Button.vue'
export const buttonVariants = cva(
  'btn inline-flex items-center justify-center gap-2 rounded-lg font-medium transition-colors disabled:opacity-50',
  {
    variants: {
      variant: { default: 'primary', outline: 'outline-btn', ghost: 'ghost' },
      size: { default: 'normal-btn', sm: 'small-btn', icon: 'icon-btn' },
    },
    defaultVariants: { variant: 'default', size: 'default' },
  },
)
export type ButtonVariants = VariantProps<typeof buttonVariants>
