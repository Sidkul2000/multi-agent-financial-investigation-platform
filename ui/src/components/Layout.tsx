import { Link, useLocation } from 'react-router-dom';

interface LayoutProps {
  children: React.ReactNode;
}

export function Layout({ children }: LayoutProps) {
  const location = useLocation();
  const isActive = (path: string) => location.pathname === path;

  return (
    <div className="min-h-screen bg-gradient-to-br from-gray-50 via-white to-gray-50">
      {/* Header */}
      <header className="sticky top-0 z-50 bg-white/95 backdrop-blur-md shadow-sm border-b border-gray-200">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex justify-between items-center py-4">
            {/* Logo and Nav */}
            <div className="flex items-center space-x-8">
              <Link to="/" className="flex items-center space-x-3 group">
                <div className="relative">
                  <div className="absolute inset-0 bg-indigo-600 rounded-xl blur-lg opacity-25 group-hover:opacity-40 transition-opacity"></div>
                  <span className="relative text-3xl">🔍</span>
                </div>
                <div>
                  <span className="text-xl font-bold bg-gradient-to-r from-indigo-600 to-purple-600 bg-clip-text text-transparent">
                    Financial Investigation
                  </span>
                  <div className="text-xs text-gray-500 font-medium">Multi-Agent Platform</div>
                </div>
              </Link>

              <nav className="hidden md:flex space-x-1">
                <Link
                  to="/investigations"
                  className={`px-4 py-2 rounded-lg text-sm font-medium transition-all duration-200 ${
                    isActive('/investigations')
                      ? 'bg-indigo-50 text-indigo-700 shadow-sm'
                      : 'text-gray-600 hover:text-gray-900 hover:bg-gray-50'
                  }`}
                >
                  📊 Investigations
                </Link>
              </nav>
            </div>

            {/* Actions */}
            <div className="flex items-center space-x-3">
              <Link
                to="/investigations/new"
                className="inline-flex items-center px-5 py-2.5 border border-transparent text-sm font-medium rounded-lg shadow-sm text-white bg-gradient-to-r from-indigo-600 to-indigo-700 hover:from-indigo-700 hover:to-indigo-800 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-indigo-500 transition-all duration-200 transform hover:scale-105"
              >
                <span className="mr-2">+</span>
                New Investigation
              </Link>
            </div>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 animate-fade-in">
        {children}
      </main>

      {/* Footer */}
      <footer className="bg-white border-t border-gray-200 mt-16">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6">
          <div className="flex flex-col md:flex-row justify-between items-center">
            <p className="text-sm text-gray-500">
              Financial Investigation Platform <span className="text-indigo-600 font-semibold">v0.1.0</span>
            </p>
            <div className="flex items-center space-x-4 mt-4 md:mt-0">
              <a href="http://localhost:8000/docs" target="_blank" rel="noopener noreferrer" className="text-sm text-gray-500 hover:text-indigo-600 transition-colors">
                📚 API Docs
              </a>
              <span className="text-gray-300">•</span>
              {/* <span className="text-sm text-gray-500">
                Powered by <span className="font-semibold text-indigo-600">Claude Sonnet 4.5</span>
              </span> */}
            </div>
          </div>
        </div>
      </footer>
    </div>
  );
}
