import { forwardRef, type InputHTMLAttributes } from 'react'
import { cn } from '../../lib/utils'

const Input = forwardRef<HTMLInputElement, InputHTMLAttributes<HTMLInputElement>>(({ className, type, ...props }, ref) => (
  <input type={type} className={cn('flex h-12 w-full rounded-xl border border-input bg-white/80 px-4 py-2 text-sm text-foreground shadow-sm outline-none transition placeholder:text-muted-foreground/55 hover:border-slate-300 focus:border-primary/45 focus:ring-4 focus:ring-ring/10 disabled:cursor-not-allowed disabled:opacity-50', className)} ref={ref} {...props} />
))
Input.displayName = 'Input'

export { Input }
