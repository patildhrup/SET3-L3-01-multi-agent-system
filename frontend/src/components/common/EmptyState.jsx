import { Inbox } from 'lucide-react';

export default function EmptyState({
  icon: Icon = Inbox,
  title = 'Nothing here yet',
  description = '',
  action = null,
}) {
  return (
    <div className="flex flex-col items-center justify-center text-center py-14 px-6 rounded-2xl border border-dashed border-[#26324a] bg-[#0f1522]/50">
      <div className="h-12 w-12 rounded-2xl bg-[#182235] border border-[#24324a] flex items-center justify-center text-[#6b7a91] mb-4">
        <Icon className="h-6 w-6" />
      </div>
      <h3 className="text-sm font-semibold text-[#eef2f8]">{title}</h3>
      {description && <p className="text-xs text-[#8a96aa] mt-1.5 max-w-sm leading-relaxed">{description}</p>}
      {action && <div className="mt-5">{action}</div>}
    </div>
  );
}
