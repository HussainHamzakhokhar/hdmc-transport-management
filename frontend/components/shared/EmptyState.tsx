import { DumperTruck } from "@/components/brand/Illustrations";

interface EmptyStateProps {
  title: string;
  description?: string;
  action?: React.ReactNode;
  icon?: React.ReactNode;
}

function EmptyState({ title, description, action, icon }: EmptyStateProps) {
  return (
    <div className="flex flex-col items-center justify-center py-12 px-4 text-center">
      <div className="relative mb-4">
        <DumperTruck load={false} className="w-44 h-auto opacity-90" />
        {icon && <div className="absolute -top-2 -right-4 bg-white rounded-full p-2 shadow text-brand-600">{icon}</div>}
      </div>
      <h3 className="text-base font-semibold text-gray-700">{title}</h3>
      {description && <p className="mt-1 text-sm text-gray-500 max-w-md">{description}</p>}
      {action && <div className="mt-6">{action}</div>}
    </div>
  );
}

export { EmptyState };
export default EmptyState;
