import { Scan } from 'lucide-react';
import ComparisonTable from './ComparisonTable';

export default function IdentityVerification({ comparison = {} }) {
  return (
    <div className="bg-white rounded-lg border border-gray-100 shadow-sm overflow-hidden">
      <div className="px-5 py-4 flex items-center gap-2">
        <Scan className="text-indigo-600" size={20} />
        <h3 className="font-semibold text-gray-800">Identity Verification</h3>
      </div>
      <div className="p-2">
        <ComparisonTable comparison={comparison} />
      </div>
    </div>
  );
}
