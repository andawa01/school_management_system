import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'

interface SearchFormProps {
  value: string
  onChange: (value: string) => void
  onSubmit: () => void
  placeholder: string
  ariaLabel: string
}

/** Search input with a submit button. The parent owns the value. */
export function SearchForm({
  value,
  onChange,
  onSubmit,
  placeholder,
  ariaLabel,
}: SearchFormProps) {
  return (
    <form
      className="flex flex-1 gap-2"
      onSubmit={(event) => {
        event.preventDefault()
        onSubmit()
      }}
    >
      <Input
        aria-label={ariaLabel}
        placeholder={placeholder}
        value={value}
        onChange={(event) => onChange(event.target.value)}
      />
      <Button type="submit" variant="outline">
        Search
      </Button>
    </form>
  )
}
