import { forwardRef, type LabelHTMLAttributes } from 'react'
import { cn } from '../../lib/utils'

const Label = forwardRef<HTMLLabelElement, LabelHTMLAttributes<HTMLLabelElement>>(({ className, ...props }, ref) => (
  <label ref={ref} className={cn('text-[13px] font-semibold text-slate-700', className)} {...props} />
))
Label.displayName = 'Label'

export { Label }
